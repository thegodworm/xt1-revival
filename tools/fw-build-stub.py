#!/usr/bin/env python3
"""Assemble and verify the first injectable stub for the X-T1.

The point of this file is that it does not trust itself. The bytes come from a
real assembler (clang's ARM backend) and are then *decoded* by an independent
decoder below and compared against the semantics the source claims. A hard-coded
table of expected bytes would only prove that the same person typed the source
and the table consistently.

Checks, any of which refuses the build:

  1. clang accepts the source for armv7a               (toolchain present)
  2. the object has no relocations                     (machine-level statement
                                                        of "position independent":
                                                        nothing is left for a
                                                        linker to resolve)
  3. every instruction decodes to one of six reviewed   (no hidden absolute
     forms; anything else is refused, not described)     branch or address)
  4. the only memory-touching instruction is the push  (cannot fault on a store)
  5. push list == pop list minus pc, and r4/lr handled  (caller survives)
  6. size <= FIRM_IMG_PROPS_MAX from the model header   (no overwriting the
                                                        next function)

Usage: python3 tools/fw-build-stub.py [--quiet]

Exit codes: 0 verified, 2 usage, 3 verification failure, 4 toolchain missing.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "reverse-engineering/patches/xt1-552/stub-delay.S"
HEADER = ROOT / "reverse-engineering/patches/xt1_552.h"
IMAGE = ROOT / "reverse-engineering/firmware/official/FWUP0005.DAT"
OUTDIR = ROOT / "reverse-engineering/firmware/artifacts/stub-delay"

# The stub's claim, as data. Each entry is what the instruction must *mean*.
# (mnemonic, *operands) in instruction order, and the branch target is a byte
# offset inside the blob so a mis-sized instruction earlier is caught.
EXPECTED = [
    ("push", frozenset({4, 14})),        # {r4, lr}
    ("movw", 4, 0x0000),                 # r4  = 0x????0000
    ("movt", 4, 0x0200),                 # r4 |= 0x0200_0000  -> 0x02000000
    ("subs", 4, 4, 1),                   # r4  = r4 - 1, flags
    ("bne", 12),                         # back to the `subs` at offset 12
    ("pop", frozenset({4, 15})),         # {r4, pc}
]
ITERATIONS = 0x02000000


class Failure(Exception):
    """A check that failed; the message is the report."""


# --------------------------------------------------------------------------- #
# assembling
# --------------------------------------------------------------------------- #

def assemble(source: Path) -> bytes:
    """Assemble with clang and return the .text bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "stub.o"
        cmd = ["clang", "--target=armv7a-none-eabi", "-march=armv7-a",
               "-mno-thumb", "-c", "-x", "assembler", str(source), "-o", str(obj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            if "unknown target" in r.stderr or "no target" in r.stderr.lower():
                raise Failure("clang cannot assemble for armv7a here:\n" + r.stderr.strip())
            raise Failure("assembly failed:\n" + r.stderr.strip())
        return text_and_sections(obj.read_bytes())[0]


def elf_sections(blob: bytes) -> tuple[dict[str, bytes], list[str]]:
    """Minimal ELF32-LE reader: section name -> contents, plus the name list."""
    if blob[:4] != b"\x7fELF" or blob[4] != 1 or blob[5] != 1:
        raise Failure("clang did not produce a 32-bit little-endian ELF")
    shoff, = struct.unpack_from("<I", blob, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", blob, 0x2E)
    if not (shentsize == 40 and 0 < shnum < 100):
        raise Failure(f"implausible ELF section table (entsize={shentsize}, n={shnum})")
    raw = []
    for i in range(shnum):
        base = shoff + i * shentsize
        name, typ, _flags, _addr, off, size = struct.unpack_from("<IIIIII", blob, base)
        raw.append((name, typ, off, size))
    strtab_off, strtab_size = raw[shstrndx][2], raw[shstrndx][3]
    strtab = blob[strtab_off:strtab_off + strtab_size]

    def name_of(idx: int) -> str:
        end = strtab.find(b"\0", idx)
        return strtab[idx:end].decode("ascii", "replace")

    sections: dict[str, bytes] = {}
    names: list[str] = []
    for name, typ, off, size in raw:
        nm = name_of(name)
        names.append(nm)
        sections[nm] = blob[off:off + size]
    return sections, names


def text_and_sections(blob: bytes) -> tuple[bytes, list[str]]:
    sections, names = elf_sections(blob)
    if ".text" not in sections:
        raise Failure("no .text section in the object")
    return sections[".text"], names


# --------------------------------------------------------------------------- #
# decoding (independent of the assembler)
# --------------------------------------------------------------------------- #

def decode(word: int, offset: int, length: int) -> tuple:
    """Decode one A32 word into the same tuple shape as EXPECTED."""
    cond = word >> 28

    # stmdb sp!, {..}  = push ; ldmia sp!, {..} = pop
    if (word & 0xFFFF0000) == 0xE92D0000:          # stmdb, W=1, rn=13
        return ("push", frozenset(i for i in range(16) if word >> i & 1))
    if (word & 0xFFFF0000) == 0xE8BD0000:          # ldmia, W=1, rn=13
        return ("pop", frozenset(i for i in range(16) if word >> i & 1))
    # movw / movt (cond = AL, not PC-relative, no literal)
    if (word & 0xFFF00000) == 0xE3000000:
        imm = ((word >> 4) & 0xF000) | (word & 0xFFF)
        return ("movw", (word >> 12) & 0xF, imm)
    if (word & 0xFFF00000) == 0xE3400000:
        imm = ((word >> 4) & 0xF000) | (word & 0xFFF)
        return ("movt", (word >> 12) & 0xF, imm)
    # subs Rd, Rn, #imm  (data processing, I=1, S=1, opcode=SUB)
    if ((word & 0x0FE00000) == 0x02400000
            and (word & 0x00100000) == 0x00100000
            and (word & 0x000F0000) != 0):
        return ("subs", (word >> 12) & 0xF, (word >> 16) & 0xF, word & 0xFFF)
    # conditional branch
    if (word & 0x0F000000) == 0x0A000000 and cond < 0xE:
        imm = word & 0xFFFFFF
        if imm & 0x800000:
            imm -= 0x1000000
        return ("b" + COND_NAMES[cond], offset + 8 + imm * 4)
    raise Failure(f"instruction at +{offset} is not one of the reviewed forms: "
                  f"0x{word:08x} (decode refused, not described)")


COND_NAMES = {
    0x0: "eq", 0x1: "ne", 0x2: "cs", 0x3: "cc", 0x4: "mi", 0x5: "pl",
    0x6: "vs", 0x7: "vc", 0x8: "hi", 0x9: "ls", 0xA: "ge", 0xB: "lt",
    0xC: "gt", 0xD: "le",
}

MNEMONIC_TEXT = {
    "push": lambda a: "push {" + ", ".join(reg_name(i) for i in sorted(a[1])) + "}",
    "pop": lambda a: "pop {" + ", ".join(reg_name(i) for i in sorted(a[1])) + "}",
    "movw": lambda a: f"movw r{a[1]}, #0x{a[2]:x}",
    "movt": lambda a: f"movt r{a[1]}, #0x{a[2]:x}",
    "subs": lambda a: f"subs r{a[1]}, r{a[2]}, #0x{a[3]:x}",
    "bne": lambda a: f"bne 0x{a[1]:08x}",
}


def reg_name(i: int) -> str:
    return ("r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9",
            "r10", "r11", "r12", "sp", "lr", "pc")[i]


def verify(code: bytes, max_size: int) -> list[str]:
    """Every check from the docstring. Returns the decoded listing."""
    if len(code) % 4:
        raise Failure(f"code length {len(code)} is not a multiple of 4")
    words = list(struct.unpack(f"<{len(code) // 4}I", code))
    decoded = [decode(w, i * 4, len(code)) for i, w in enumerate(words)]

    if len(decoded) != len(EXPECTED):
        raise Failure(f"expected {len(EXPECTED)} instructions, got {len(decoded)}")
    for i, (got, want) in enumerate(zip(decoded, EXPECTED)):
        if got[0] != want[0] or got[1:] != want[1:]:
            raise Failure(f"instruction {i} at +{i * 4} decodes to {got}, "
                          f"the source claims {want}")

    allowed = {e[0] for e in EXPECTED}
    stray = {d[0] for d in decoded} - allowed
    if stray:
        raise Failure(f"unexpected instruction class(es): {sorted(stray)}")

    # the only memory-touching instruction must be the push
    for i, d in enumerate(decoded):
        if d[0] == "push" and i != 0:
            raise Failure(f"a second push at +{i * 4}: stack discipline is unclear")
    if decoded[0][0] != "push" or decoded[-1][0] != "pop":
        raise Failure("stub does not open with push and close with pop")

    saved = set(decoded[0][1])
    restored = set(decoded[-1][1])
    if 14 not in saved:
        raise Failure("lr is not saved, so the return address is destroyed")
    if restored != (saved - {14}) | {15}:
        raise Failure(f"pop {sorted(restored)} does not restore exactly what "
                      f"push {sorted(saved)} saved plus pc")

    used = {d[1] for d in decoded if d[0] in ("movw", "movt", "subs")}
    if not used <= saved:
        raise Failure(f"register(s) {sorted(used)} are modified but not saved")

    for d in decoded:
        if d[0].startswith("b") and not 0 <= d[1] < len(code):
            raise Failure(f"branch leaves the stub (target {d[1]}): that is an "
                          f"absolute control transfer, which the load delta breaks")

    # the patcher itself refuses on `FIRM_IMG_PROPS_MAX <= asm.length`, i.e. an
    # exact fit is rejected too - match that rule, not a looser one
    if len(code) >= max_size:
        raise Failure(f"stub is {len(code)} bytes; the patcher refuses at "
                      f"FIRM_IMG_PROPS_MAX = {max_size}")

    return [f"{i * 4:04x}  {words[i]:08x}  {MNEMONIC_TEXT[d[0]](d)}"
            for i, d in enumerate(decoded)]


# --------------------------------------------------------------------------- #

def header_limits() -> tuple[int, int, int]:
    text = HEADER.read_text()
    def grab(pattern: str) -> int:
        m = re.search(pattern, text, re.M)
        if not m:
            raise Failure(f"could not read {pattern!r} from {HEADER.name}")
        return int(m.group(1), 0)
    site = grab(r"^#define FIRM_IMG_PROPS\s+(0x[0-9a-fA-F]+)")
    cap = grab(r"^#define FIRM_IMG_PROPS_MAX\s+(\d+)")
    delta = grab(r"^#define MODEL_LOAD_DELTA\s+(0x[0-9a-fA-F]+)")
    return site, cap, delta


def current_site_bytes(site: int, length: int) -> dict | None:
    """What the stock image holds at the site, for the record.

    The container stores the payload XOR 0xFF (F048), so the file's bytes are
    not the instructions: a byte diff sees the stored form, a disassembler needs
    the plain one. Both are recorded. The plain form is asserted to be the
    prologue F049 documented, so a wrong or shifted site is refused here rather
    than described as if it were right.
    """
    if not IMAGE.exists():
        return None
    spec = importlib.util.spec_from_file_location("fw_repack", ROOT / "tools/fw-repack.py")
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    # dataclass() looks its class up in sys.modules, so the module has to be
    # registered before it is executed
    sys.modules["fw_repack"] = mod
    spec.loader.exec_module(mod)
    stored = mod.parse(IMAGE.read_bytes()).payload[site:site + length]
    plain = bytes(b ^ 0xFF for b in stored)
    word, = struct.unpack_from("<I", plain, 0)
    if word != 0xE92D4800:
        raise Failure(f"payload 0x{site:08x} holds 0x{word:08x}, not the documented "
                      f"e92d4800 prologue - the site moved; do not inject here")
    return {"plain": plain.hex(), "stored": stored.hex(),
            "prologue": f"0x{word:08x} push {{r11, lr}}"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quiet", action="store_true", help="only print failures and the verdict")
    args = ap.parse_args()

    site, cap, delta = header_limits()
    try:
        code = assemble(SOURCE)
        listing = verify(code, cap)
    except Failure as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 4 if "clang cannot" in str(e) else 3

    # relocation check, from a fresh object so the assertion is about the same file
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "stub.o"
        subprocess.run(["clang", "--target=armv7a-none-eabi", "-march=armv7-a",
                        "-mno-thumb", "-c", "-x", "assembler", str(SOURCE), "-o", str(obj)],
                       check=True, capture_output=True)
        secs, names = elf_sections(obj.read_bytes())
        rel = [n for n in names if n.startswith(".rel") or n.startswith(".rela")]
        if rel:
            print(f"FAIL: object has relocations ({', '.join(rel)}); the stub is not "
                  f"self-contained", file=sys.stderr)
            return 3
        if ".text" in secs and secs[".text"] != code:
            print("FAIL: two assembles of the same source disagree", file=sys.stderr)
            return 3

    try:
        replaces = current_site_bytes(site, len(code))
    except Failure as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 3

    digest = hashlib.sha256(code).hexdigest()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / "stub.bin").write_bytes(code)

    cycles = ITERATIONS * 4 + 4
    table = {f"{mhz} MHz": round(cycles / (mhz * 1e6), 3) for mhz in (100, 200, 400, 800)}
    meta = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "stub_sha256": digest,
        "size": len(code),
        "bytes": code.hex(),
        "payload_offset": site,
        "run_address": site + delta,
        "max_size": cap,
        "iterations": ITERATIONS,
        "estimated_cycles": cycles,
        "seconds_by_clock": table,
        "listing": listing,
        "replaces": replaces,
        "note": "one call costs the table above; nothing is written to memory",
    }
    (OUTDIR / "stub.json").write_text(json.dumps(meta, indent=2) + "\n")
    (OUTDIR / "MANIFEST.sha256").write_text(
        f"{digest}  stub.bin\n"
        f"{hashlib.sha256((OUTDIR / 'stub.json').read_bytes()).hexdigest()}  stub.json\n")

    if not args.quiet:
        print(f"source   {SOURCE.relative_to(ROOT)}")
        print(f"site     payload 0x{site:08x}  ->  runs at 0x{site + delta:08x}")
        for line in listing:
            print(f"  {line}")
        print(f"size     {len(code)} / {cap} bytes   sha256 {digest}")
        print("cost     " + ", ".join(f"{k}: {v}s" for k, v in table.items()))
        if replaces:
            print(f"replaces {replaces['plain']}  (prologue {replaces['prologue']})")
            print(f"         {replaces['stored']}  <- as stored in the container, XOR 0xFF")
    print("VERIFIED - clang output decoded and matched the source's claim")
    return 0


if __name__ == "__main__":
    sys.exit(main())
