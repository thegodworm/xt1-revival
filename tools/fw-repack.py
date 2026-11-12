#!/usr/bin/env python3
"""
XT1 Revival — repack a Fujifilm firmware container with a corrected field.

Why this exists
---------------
A modified image has to carry a checksum field that moves with the payload.
FujiHack's patcher never recomputes that field; it *shifts* the stored value by
the difference between plain-byte sums of the bytes it replaces (F048 §1). This
tool applies the same arithmetic over the whole payload, and refuses to write
anything unless its own invariants hold on the result.

The invariant, stated once:

    K  ≡  checksum_stored − Σ(payload bytes XOR 0xFF)     (mod 2^32)

`K` is unknown, non-zero and image-specific (`0xf7336111` on X-T1 5.52,
`0x1fa7fd33` on X-A2 1.30 — F048 §2). So this tool never invents the field: it
preserves `K` and moves the stored value by exactly the change in the sum. If a
change alters `K`, the tool refuses, because that would mean the container's
arithmetic is not the one the patcher implements.

What this is NOT
----------------
* **Not a flashing tool and not permission to flash.** Whether the X-T1 updater
  checks this field at all is unknown; recovery from a bricked body has not been
  reverse engineered (F048 §3, gate G3). Writing a file on this desk is allowed
  under D074; installing one is barred until G3 and G4 are satisfied.
* **Not a guide to what is safe to change.** Choosing bytes to modify is G2: the
  X-T1 header names an injection site (F049) but nothing has ever run there. This
  tool will happily write a broken image if you tell it to; that is what
  `--verify` and the self-test are for.
* **Not a parity claim about acceptance.** Byte-identical agreement with the
  upstream patcher (checked in the commit that added this file) proves the
  arithmetic matches; it does not prove a camera accepts the result.

Usage
-----
    tools/fw-repack.py --list FWUP0005.DAT
    tools/fw-repack.py --self-test FWUP0005.DAT
    tools/fw-repack.py --version-bump FWUP0005.DAT -o /tmp/bump.dat
    tools/fw-repack.py --set-version 5.53 FWUP0005.DAT -o /tmp/ver.dat
    tools/fw-repack.py --write payload+0x40=ff FWUP0005.DAT -o /tmp/edit.dat
    tools/fw-repack.py --inject stub.bin --header xt1_552.h --version-bump FWUP0005.DAT -o /tmp/stub.dat
    tools/fw-repack.py --verify FWUP0005.DAT /tmp/edit.dat
    tools/fw-repack.py --check --header xt1_552.h FWUP0005.DAT

Exit codes: 0 success · 1 refusal or usage error · 3 self-check failure.
A refusal is an outcome, not a crash: the tool prints why and writes nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

XOR = 0xFF
MASK = 0xFFFFFFFF
CODE_SIZES = {1: 64, 2: 128, 3: 512, 4: 512, 5: 512, 6: 512, 8: 512}


class Refused(Exception):
    """The requested operation would break an invariant, so nothing was written."""


class SelfCheckFailed(Exception):
    """The tool's own invariants do not hold on this input; do not trust it."""


# --------------------------------------------------------------------------- #
# container
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Container:
    blob: bytes
    type_: int
    code: bytes
    version1: int
    version2: int
    field: int
    device: int

    @property
    def size(self) -> int:
        return len(self.code) + 20

    @property
    def payload(self) -> bytes:
        return self.blob[self.size:]

    @property
    def version(self) -> str:
        # The minor is stored so its *hex* digits read as the decimal minor:
        # 0x52 -> "52" -> 5.52. Formatting it as decimal would mislabel images.
        return f"{self.version1}.{self.version2:02x}"

    @property
    def k(self) -> int:
        """The unknown additive constant. Must survive every repack."""
        return (self.field - plain_sum(self.payload)) & MASK


def parse(blob: bytes) -> Container:
    if len(blob) < 20 + 64:
        raise Refused(f"file is {len(blob)} bytes — too short to be a .DAT container")
    type_, = struct.unpack_from("<I", blob, 0)
    code_size = CODE_SIZES.get(type_)
    if code_size is None:
        raise Refused(f"unknown container type {type_} (known: {sorted(CODE_SIZES)})")
    size = code_size + 20
    if len(blob) < size:
        raise Refused(f"type {type_} needs a {size}-byte header, file is {len(blob)}")
    code = blob[4:4 + code_size]
    if code[0] != 0x33:
        raise Refused(f"model code does not start with 0x33 (got 0x{code[0]:02x})")
    v1, v2, field, device = struct.unpack_from("<IIII", blob, 4 + code_size)
    return Container(blob, type_, code, v1, v2, field, device)


def plain_sum(payload: bytes) -> int:
    """Σ(byte XOR 0xFF) over the stored payload, mod 2^32.

    `a ^ 0xFF == 255 - a`, so this is one C-speed sum rather than a 42 MB
    comprehension; the identity is the whole point of the field, so it is worth
    being explicit that no per-byte loop is hiding an assumption.
    """
    return (len(payload) * XOR - sum(payload)) & MASK


def localised_delta(old: bytes, new: bytes, offsets) -> int:
    """Δ from only the bytes that changed, as the patcher computes it.

    The patcher sums `~old` and `~new` over its injection site. Over the whole
    payload the same quantity is `Σold − Σnew` on stored bytes, because the
    255−a terms cancel for bytes that do not move. Computing it both ways is
    what catches an off-by-one in either formulation.
    """
    return sum(old[o] - new[o] for o in offsets) & MASK


def diff_offsets(a: bytes, b: bytes) -> list[int]:
    """Byte offsets that differ. Done with one big-int XOR: 42 MB in C time."""
    if len(a) != len(b):
        raise Refused(f"length changed: {len(a)} -> {len(b)}")
    n = len(a)
    x = int.from_bytes(a, "big") ^ int.from_bytes(b, "big")
    hits = []
    while x:
        low = x & -x
        i = low.bit_length() - 1
        hits.append(n - 1 - (i >> 3))
        x ^= low
    return sorted(set(hits))


def apply(blob: bytes, changes: dict[int, bytes], *, version1=None, version2=None,
          keep_field: bool = False) -> bytes:
    """Return a repacked image. Raises Refused rather than writing anything bad."""
    src = parse(blob)
    buf = bytearray(blob)

    for off in changes:
        if off < src.size:
            raise Refused(
                f"offset 0x{off:x} is inside the header (payload starts at "
                f"0x{src.size:x}); header fields are set by --set-version only")
        for i in range(len(changes[off])):
            if off + i >= len(buf):
                raise Refused(f"write at 0x{off:x}+{i} runs past end of file")

    if version1 is not None:
        struct.pack_into("<I", buf, 4 + len(src.code), version1)
    if version2 is not None:
        struct.pack_into("<I", buf, 8 + len(src.code), version2)

    for off, data in changes.items():
        buf[off:off + len(data)] = data

    out = bytes(buf)
    dst = parse(out)

    moved = diff_offsets(out, blob)
    non_header = [o for o in moved if o >= src.size]
    stored_delta = localised_delta(blob, out, non_header)
    # ΔΣplain = Σplain_new - Σplain_old = Σstored_old - Σstored_new
    whole_delta = (plain_sum(dst.payload) - plain_sum(src.payload)) & MASK
    if stored_delta != whole_delta:
        raise Refused(
            f"delta disagreement: changed-region sum 0x{stored_delta:08x} vs "
            f"whole-payload sum 0x{whole_delta:08x} — one of the two is wrong")

    new_field = (src.field + whole_delta) & MASK
    if not keep_field:
        struct.pack_into("<I", buf, len(src.code) + 12, new_field)
    result = bytes(buf)

    if keep_field:
        # Deliberate invariant violation: this is a control, not a candidate.
        problems = verify_keep_field(blob, result, changes, version1, version2)
        if problems:
            raise Refused("post-write verification failed (--keep-field):\n  - "
                          + "\n  - ".join(problems))
        return result

    problems = verify(blob, result)
    if problems:
        raise Refused("post-write verification failed:\n  - " + "\n  - ".join(problems))
    return result


def verify_keep_field(original: bytes, candidate: bytes, changes: dict[int, bytes],
                      version1, version2) -> list[str]:
    """Checks for a *deliberate* violation: payload edited, field left stock.

    `verify()` cannot be used here — it rejects exactly what this mode exists to build. So the
    checks run the other way: nothing may move except what was asked for, and the arithmetic must
    be consistent with a field that is no longer tracking the payload (K falls by the delta).

    This exists because no image has ever been flashed with a payload edit and a stock field, and
    that one untested combination decides whether payload patching is possible at all (TASKS.md).
    """
    problems: list[str] = []
    try:
        a, b = parse(original), parse(candidate)
    except Refused as exc:
        return [f"cannot parse: {exc}"]
    if len(original) != len(candidate):
        return [f"size changed: {len(original)} -> {len(candidate)}"]
    if a.code != b.code:
        problems.append("model allowlist changed — the body would refuse the image")
    if a.device != b.device:
        problems.append(f"device_type changed: {a.device} -> {b.device}")
    if a.type_ != b.type_:
        problems.append(f"container type changed: {a.type_} -> {b.type_}")
    if b.field != a.field:
        problems.append(f"field moved 0x{a.field:08x} -> 0x{b.field:08x}, "
                        "which is not what --keep-field asks for")

    allowed: set[int] = set()
    for off, data in changes.items():
        allowed |= set(range(off, off + len(data)))
    if version1 is not None and b.version1 != a.version1:
        allowed |= set(range(4 + len(a.code), 8 + len(a.code)))
    if version2 is not None and b.version2 != a.version2:
        allowed |= set(range(8 + len(a.code), 12 + len(a.code)))
    strays = [o for o in diff_offsets(original, candidate) if o not in allowed]
    if strays:
        problems.append(f"{len(strays)} byte(s) moved that were not requested "
                        f"({[hex(o) for o in strays[:4]]})")

    delta = (plain_sum(b.payload) - plain_sum(a.payload)) & MASK
    expected_k = (a.k - delta) & MASK
    if b.k != expected_k:
        problems.append(f"implied K is 0x{b.k:08x}, expected 0x{expected_k:08x} for a fixed "
                        f"field and a payload delta of 0x{delta:08x}")
    return problems


def read_header_macros(path: Path, names: tuple[str, ...]) -> dict[str, int]:
    """Pull integer #defines out of a model header. Refuses rather than guesses."""
    if not path.is_file():
        raise Refused(f"no such model header: {path}")
    text = path.read_text()
    found: dict[str, int] = {}
    for name in names:
        m = re.search(rf"^#define\s+{name}\s+(0x[0-9a-fA-F]+|\d+)\b", text, re.M)
        if not m:
            raise Refused(f"{path.name} does not define {name}; cannot place a stub")
        found[name] = int(m.group(1), 0)
    return found


def injection_changes(blob: bytes, stub: bytes, site: int, cap: int | None) -> tuple[int, bytes]:
    """Map a plain stub to stored payload bytes, refusing everything the patcher would.

    The container stores the payload XOR 0xFF (F048), so writing the stub's bytes
    verbatim would install code that nothing can execute: the decoded bytes are
    what run. That conversion is the whole reason this cannot be done with
    `--write OFF=HEX` and a clear head.
    """
    src = parse(blob)
    if site < 0:
        raise Refused(f"injection site 0x{site:x} is negative")
    if site % 4:
        raise Refused(f"injection site 0x{site:x} is not word-aligned; ARM code "
                      f"cannot start there")
    if not stub:
        raise Refused("the stub is empty")
    if len(stub) % 4:
        raise Refused(f"the stub is {len(stub)} bytes, not a whole number of instructions")
    if cap is not None and len(stub) >= cap:
        raise Refused(f"the stub is {len(stub)} B; the patcher refuses at "
                      f"FIRM_IMG_PROPS_MAX = {cap} (it tests MAX <= length, so an "
                      f"exact fit is not enough)")
    if site + len(stub) > len(src.payload):
        raise Refused(f"0x{site:x}+{len(stub)} runs past the end of the payload")
    if cap is not None and site + cap > len(src.payload):
        raise Refused(f"the declared window 0x{site:x}+{cap} runs past the end of the payload")
    return src.size + site, bytes(b ^ XOR for b in stub)


def verify_injection(blob: bytes, out: bytes, window: tuple[int, int], stub: bytes) -> None:
    """An injected image may differ only inside the stub and the checksum field.

    `apply()` has already checked the arithmetic; this is the different question
    of collateral: if some other byte moved, the image contains something nobody
    asked for and must not be written.
    """
    src = parse(blob)
    dst = parse(out)
    field = set(range(len(src.code) + 12, len(src.code) + 16))
    allowed = set(range(*window)) | field
    # a requested version change is a legitimate edit, but only that: the byte
    # ranges are allowed because the value actually differs, not because a flag
    # was passed
    if dst.version1 != src.version1:
        allowed |= set(range(4 + len(src.code), 8 + len(src.code)))
    if dst.version2 != src.version2:
        allowed |= set(range(8 + len(src.code), 12 + len(src.code)))
    strays = [o for o in diff_offsets(blob, out) if o not in allowed]
    if strays:
        raise Refused(f"{len(strays)} byte(s) outside the stub and the field moved "
                      f"({[hex(o) for o in strays[:4]]})")
    back = bytes(b ^ XOR for b in out[window[0]:window[1]])
    if back != stub:
        raise Refused("the written image does not decode back to the stub that was injected")


def verify(original: bytes, candidate: bytes) -> list[str]:
    """Differences that make `candidate` unusable. Empty list means it holds."""
    problems: list[str] = []
    try:
        a = parse(original)
        b = parse(candidate)
    except Refused as exc:
        return [f"cannot parse: {exc}"]

    if len(original) != len(candidate):
        problems.append(f"size changed: {len(original)} -> {len(candidate)}")
        return problems
    if a.code != b.code:
        problems.append("model allowlist changed — the body would refuse the image")
    if a.device != b.device:
        problems.append(f"device_type changed: {a.device} -> {b.device}")
    if a.type_ != b.type_:
        problems.append(f"container type changed: {a.type_} -> {b.type_}")

    delta = (plain_sum(b.payload) - plain_sum(a.payload)) & MASK
    if (a.field + delta) & MASK != b.field:
        problems.append(
            f"field does not track the payload: expected 0x{(a.field + delta) & MASK:08x}, "
            f"found 0x{b.field:08x} (delta 0x{delta:08x})")
    if a.k != b.k:
        problems.append(
            f"additive constant changed: 0x{a.k:08x} -> 0x{b.k:08x}; this container's "
            f"arithmetic is not the one the delta rule models")
    return problems


# --------------------------------------------------------------------------- #
# reporting
# --------------------------------------------------------------------------- #

def describe(blob: bytes, label: str) -> None:
    c = parse(blob)
    print(f"{label}")
    print(f"  size          : {len(blob)} bytes ({len(blob) / 2**20:.1f} MiB)")
    print(f"  sha256        : {hashlib.sha256(blob).hexdigest()}")
    print(f"  container type: {c.type_}  (code {len(c.code)} B, header 0x{c.size:x})")
    print(f"  version       : {c.version}  (v1={c.version1}, v2=0x{c.version2:02x})")
    print(f"  device_type   : {c.device}  "
          f"({'camera' if c.device == 1 else 'NOT 1 — check before trusting the layout'})")
    if c.device == 2:
        print("  ! the patcher calls device_type 2 'a lens'; this is not a camera image")
    print(f"  stored field  : 0x{c.field:08x}")
    print(f"  Σ(plain)      : 0x{plain_sum(c.payload):08x}  (payload, mod 2^32)")
    print(f"  implied K     : 0x{c.k:08x}  (unknown constant; preserved by this tool)")


# --------------------------------------------------------------------------- #
# self-test
# --------------------------------------------------------------------------- #

def self_test(blob: bytes) -> int:
    """Check the invariants *and* that the checks can fail.

    A test suite whose negative control does not fail is not a test suite. Every
    positive assertion here is paired with a deliberately corrupted image that
    `verify` must reject, and one check asserts the rejection actually happens.
    """
    results: list[tuple[bool, str, str]] = []

    def check(ok: bool, name: str, detail: str = "") -> None:
        results.append((ok, name, detail))

    src = parse(blob)
    payload_start = src.size

    # 1. identity — the strongest single statement about the arithmetic
    identity = apply(blob, {})
    check(identity == blob, "identity repack is byte-exact",
          "checksum rewritten with the same value" if identity == blob else
          f"{len(diff_offsets(blob, identity))} byte(s) moved with no change requested")

    # 2. one payload byte, and the field follows the sum
    off = payload_start + 0x40
    edit = bytes([blob[off] ^ 0x01])
    one = apply(blob, {off: edit})
    a, b = parse(blob), parse(one)
    delta = (plain_sum(b.payload) - plain_sum(a.payload)) & MASK
    check((a.field + delta) & MASK == b.field, "field moves by the payload sum delta",
          f"0x{a.field:08x} + 0x{delta:08x} -> 0x{b.field:08x}")
    check(a.k == b.k, "constant K survives a payload edit",
          f"0x{a.k:08x}" if a.k == b.k else f"0x{a.k:08x} -> 0x{b.k:08x}")
    moved = diff_offsets(blob, one)
    strays = [o for o in moved if o not in (off,) and not (payload_start - 8 <= o < payload_start - 4)]
    check(not strays, "no collateral byte changes",
          f"stray at {[hex(o) for o in strays[:4]]}" if strays else
          f"{len(moved)} byte(s) moved (payload byte + field)")
    check(len(one) == len(blob), "size preserved", f"{len(one)} bytes")

    # 3. negative control — the verify path must actually reject
    corrupt = bytearray(one)
    struct.pack_into("<I", corrupt, payload_start - 8, (b.field + 1) & MASK)
    problems = verify(blob, bytes(corrupt))
    check(bool(problems), "verify rejects a field off by one",
          problems[0] if problems else "accepted a deliberately wrong field")

    corrupt2 = bytearray(one)
    corrupt2[payload_start + 0x41] ^= 0x80
    check(bool(verify(blob, bytes(corrupt2))), "verify rejects an accounted-out payload edit",
          "a byte changed with no matching field move must fail")

    # 4. version bump: field untouched, nothing else moves
    bumped = apply(blob, {}, version2=(src.version2 + 1) & MASK)
    nb = parse(bumped)
    check(nb.version2 == (src.version2 + 1) & MASK, "version bump applied",
          f"{src.version2:#04x} -> {nb.version2:#04x}")
    check(nb.field == src.field, "version bump leaves the field alone",
          "the patcher does the same: no injections, no checksum arithmetic")
    vb = diff_offsets(blob, bumped)
    version_bytes = set(range(payload_start - 12, payload_start - 8))
    check(set(vb) <= version_bytes, "version bump touches only the version field",
          f"{[hex(o) for o in vb]}")
    check(not verify(blob, bumped), "bumped image verifies",
          "; ".join(verify(blob, bumped)) or "clean")

    # 4b. injection — the same arithmetic plus the guards that keep a stub inside
    #     its window. Every positive here is paired with a refusal that must fire,
    #     so a check that silently does nothing cannot pass.
    site = 0x1000
    stub = bytes(range(1, 17))
    inj_off, stored = injection_changes(blob, stub, site, None)
    check(stored != stub, "injection stores the stub XOR 0xFF",
          "the container's stored form is not the instruction bytes")
    injected = apply(blob, {inj_off: stored})
    check(bytes(b ^ 0xFF for b in parse(injected).payload[site:site + len(stub)]) == stub,
          "injected image decodes back to the stub",
          f"{len(stub)} B at payload 0x{site:x}")
    window = range(inj_off, inj_off + len(stub))
    field = range(len(src.code) + 12, len(src.code) + 16)
    inj_moved = diff_offsets(blob, injected)
    strays = [o for o in inj_moved if o not in window and o not in field]
    check(not strays, "injection moves nothing outside the window and the field",
          f"stray at {[hex(o) for o in strays[:4]]}" if strays else f"{len(inj_moved)} byte(s) moved")
    check(parse(injected).k == src.k, "injection preserves the additive constant",
          f"0x{parse(injected).k:08x}")
    check(not verify(blob, injected), "injected image verifies",
          "; ".join(verify(blob, injected)) or "clean")

    for name, kwargs in (
        ("unaligned site refused", dict(stub=stub, site=site + 2, cap=None)),
        ("partial instruction refused", dict(stub=stub[:-1], site=site, cap=None)),
        ("empty stub refused", dict(stub=b"", site=site, cap=None)),
        ("stub at the cap refused", dict(stub=stub, site=site, cap=len(stub))),
        ("window past the payload refused",
         dict(stub=stub, site=len(src.payload) - len(stub) + 4, cap=None)),
    ):
        try:
            injection_changes(blob, **kwargs)
            check(False, name, "no exception raised")
        except Refused as exc:
            check(True, name, str(exc).splitlines()[0])

    tampered = bytearray(injected)
    tampered[payload_start + 0x2000] ^= 0x01
    try:
        verify_injection(blob, bytes(tampered), (inj_off, inj_off + len(stub)), stub)
        check(False, "collateral byte rejected",
              "a change outside the stub window was accepted")
    except Refused as exc:
        check(True, "collateral byte rejected", str(exc).splitlines()[0])

    try:
        verify_injection(blob, injected, (inj_off, inj_off + len(stub)), stub[::-1])
        check(False, "wrong stub rejected",
              "an image not holding the injected stub was accepted")
    except Refused as exc:
        check(True, "wrong stub rejected", str(exc).splitlines()[0])

    # 5. refusals — each of these must raise, not warn
    for name, kwargs in (
        ("header write refused", dict(changes={0x100: b"\x00"})),
        ("out-of-range write refused", dict(changes={len(blob) + 4: b"\x00"})),
    ):
        try:
            apply(blob, **kwargs)
            check(False, name, "no exception raised")
        except Refused as exc:
            check(True, name, str(exc).splitlines()[0])

    # 6. the sums really are the same quantity, on this very payload
    whole = (plain_sum(parse(one).payload) - plain_sum(src.payload)) & MASK
    local = localised_delta(blob, one, [o for o in moved if o >= payload_start])
    check(whole == local, "changed-region and whole-payload sums agree",
          f"0x{whole:08x} vs 0x{local:08x}")

    width = max(len(n) for _, n, _ in results)
    failed = 0
    for ok, name, detail in results:
        failed += not ok
        print(f"  [{'ok' if ok else 'FAIL'}] {name.ljust(width)}  {detail}")
    print()
    if failed:
        print(f"SELF-CHECK FAILED: {failed}/{len(results)} — do not trust this input")
        return 3
    print(f"self-check passed: {len(results)}/{len(results)} invariants hold on this image")
    return 0


# --------------------------------------------------------------------------- #
# staged-artifact sweep
# --------------------------------------------------------------------------- #

def manifest_entries(path: Path) -> dict[str, str]:
    """filename -> sha256 from a MANIFEST.sha256; comments and blank lines ignored."""
    entries: dict[str, str] = {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if (len(parts) != 2 or len(parts[0]) != 64
                or any(c not in "0123456789abcdefABCDEF" for c in parts[0])):
            raise Refused(f"{path.name}:{lineno}: not a `<sha256>  <file>` line")
        entries[parts[1]] = parts[0].lower()
    return entries


def payload_declaration(manifest: Path) -> str | None:
    """Value of a `# payload:` directive in a manifest, if it has one.

    The sweep below used to infer "may this payload differ from stock?" from the
    directory *name* — anything with `stub` in it was allowed to differ, anything
    else was required to be stock. That holds only while every modified image is a
    stub, and it fails the moment an artifact changes payload for another reason,
    which is exactly the case for a one-byte edit to a display string. An explicit
    declaration can be checked; a name match cannot.
    """
    for line in manifest.read_text().splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("# payload:"):
            return stripped.split(":", 1)[1].strip().lower()
    return None


def check_artifacts(stock_blob: bytes, root: Path, header: Path | None = None) -> int:
    """Every staged image must match its manifest, its version label, and this model.

    The point is not to re-run the build. It is to make it impossible to pick up a
    file that is not what its directory says it is: a stale image is worse than a
    missing one, because it looks like the step you meant to take.
    """
    stock = parse(stock_blob)
    problems: list[str] = []
    rows: list[str] = []
    site = stub = None
    if header is not None:
        site = read_header_macros(header, ("FIRM_IMG_PROPS",))["FIRM_IMG_PROPS"]
        stub_path = root / "stub-delay/stub.bin"
        stub = stub_path.read_bytes() if stub_path.is_file() else None

    dirs = sorted(d for d in root.iterdir() if d.is_dir()) if root.is_dir() else []
    if not dirs:
        print(f"fw-repack: no artifact directories under {root}", file=sys.stderr)
        return 1

    for d in dirs:
        before = len(problems)
        entries: dict[str, str] = {}
        declared: str | None = None
        manifest = d / "MANIFEST.sha256"
        if not manifest.is_file():
            problems.append(f"{d.name}: no MANIFEST.sha256")
        else:
            try:
                entries = manifest_entries(manifest)
                declared = payload_declaration(manifest)
            except Refused as exc:
                problems.append(f"{d.name}: {exc}")
            if declared not in (None, "stock", "modified"):
                problems.append(f"{d.name}: MANIFEST declares payload {declared!r}; "
                                f"expected 'stock' or 'modified'")
                declared = None
            for name, want in entries.items():
                f = d / name
                if not f.is_file():
                    problems.append(f"{d.name}/{name}: in the manifest, missing on disk")
                elif hashlib.sha256(f.read_bytes()).hexdigest() != want:
                    problems.append(f"{d.name}/{name}: sha256 differs from its manifest "
                                    f"(stale copy, truncated transfer, or edited in place)")
            for f in sorted(d.iterdir()):
                if f.is_file() and f.name != "MANIFEST.sha256" and f.name not in entries:
                    problems.append(f"{d.name}/{f.name}: on disk but not in the manifest")

        m = re.match(r"^(\d+)\.(\d+)", d.name)
        expected = f"{int(m.group(1))}.{m.group(2)}" if m else None
        note = "no .DAT"
        for dat in sorted(d.glob("*.DAT")):
            blob = dat.read_bytes()
            label = f"{d.name}/{dat.name}"
            try:
                c = parse(blob)
            except Refused as exc:
                problems.append(f"{label}: {exc}")
                continue
            if c.device != 1:
                problems.append(f"{label}: device_type {c.device}, not a camera image")
            if c.code != stock.code:
                problems.append(f"{label}: model allowlist differs from stock")
            if c.k != stock.k:
                problems.append(f"{label}: additive constant 0x{c.k:08x} != stock 0x{stock.k:08x}")
            if expected and c.version != expected:
                problems.append(f"{label}: version is {c.version}, the directory name says {expected}")
            problems.extend(f"{label}: {p}" for p in verify(stock_blob, blob))
            if declared == "modified":
                # The manifest says the payload is meant to differ; the hash, the
                # version label, K and the field-tracks-payload rule above are
                # still enforced, so this is a declaration of intent, not a waiver.
                pass
            elif declared == "stock" and c.payload != stock.payload:
                problems.append(f"{label}: MANIFEST declares a stock payload, "
                                f"but the payload is not stock")
            elif declared is None and stub is not None and "stub" in d.name:
                got = bytes(b ^ XOR for b in c.payload[site:site + len(stub)])
                if got != stub:
                    problems.append(f"{label}: does not decode to artifacts/stub-delay/stub.bin")
            elif declared is None and "stub" not in d.name and c.payload != stock.payload:
                problems.append(f"{label}: no stub in its name and no `# payload:` "
                                f"declaration, but the payload is not stock")
            note = f"{c.version:<7} diff {len(diff_offsets(stock_blob, blob)):>2} B"
        rows.append(f"  {'OK  ' if len(problems) == before else 'FAIL'} {d.name:<24} {note}")

    print(f"staged artifacts under {root}")
    for row in rows:
        print(row)
    if stub is None:
        print("  (no --header given: hashes and versions checked, stub contents not)")
    print()
    if problems:
        print("VERDICT: unusable — do not flash any of these")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"VERDICT: holds — {len(dirs)} directories match their manifests, their versions "
          f"and this model")
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def parse_change(spec: str, header_size: int) -> tuple[int, bytes]:
    if "=" not in spec:
        raise Refused(f"--write wants OFFSET=HEXBYTES, got {spec!r}")
    where, hexdata = spec.split("=", 1)
    try:
        data = bytes.fromhex(hexdata)
    except ValueError as exc:
        raise Refused(f"--write payload is not hex: {exc}") from exc
    if not data:
        raise Refused("--write payload is empty")
    where = where.strip().lower()
    base = 0
    if where.startswith("payload+"):
        base, where = header_size, where[len("payload+"):]
    try:
        off = base + int(where, 0)
    except ValueError as exc:
        raise Refused(f"--write offset {where!r} is not a number") from exc
    return off, data


def parse_version(text: str) -> tuple[int, int]:
    try:
        major, minor = text.split(".", 1)
    except ValueError:
        raise Refused("--set-version wants MAJOR.MINOR, e.g. 5.53") from None
    try:
        major_i, minor_i = int(major, 10), int(minor, 16)
    except ValueError as exc:
        raise Refused(f"--set-version {text!r}: {exc}") from exc
    if not 0 <= major_i <= MASK or not 0 <= minor_i <= 0xFF:
        raise Refused("--set-version out of range for a u32 major / u8 minor")
    if len(minor) > 2 or any(c not in "0123456789abcdefABCDEF" for c in minor):
        raise Refused("--set-version minor must be one or two hex digits (0x00..0xff)")
    return major_i, minor_i


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dat", type=Path, help="stock firmware .DAT to read")
    ap.add_argument("--list", action="store_true", help="print the header and the implied K, then stop")
    ap.add_argument("--self-test", action="store_true",
                    help="exercise every invariant, with negative controls; exit 3 on failure")
    ap.add_argument("--verify", metavar="CANDIDATE", type=Path,
                    help="check CANDIDATE against the stock image and exit")
    ap.add_argument("--version-bump", action="store_true",
                    help="increment the minor version exactly as the upstream patcher does")
    ap.add_argument("--set-version", metavar="MAJOR.MINOR",
                    help="set an explicit version (minor read as hex, like the container)")
    ap.add_argument("--check", action="store_true",
                    help="validate every staged artifact against its manifest, version label and model")
    ap.add_argument("--artifacts", metavar="DIR", type=Path, default=None,
                    help="artifact root for --check (default: ../artifacts next to the stock image)")
    ap.add_argument("--write", metavar="OFFSET=HEX", action="append", default=[],
                    help="replace payload bytes at OFFSET (hex, or payload+0xNN); repeatable")
    ap.add_argument("--inject", metavar="STUB", type=Path, default=None,
                    help="install STUB (a plain ARM binary) at FIRM_IMG_PROPS; needs --header or --at")
    ap.add_argument("--header", metavar="PATH", type=Path, default=None,
                    help="model header to read FIRM_IMG_PROPS and FIRM_IMG_PROPS_MAX from")
    ap.add_argument("--at", metavar="OFFSET", default=None,
                    help="payload offset for --inject (hex or decimal) instead of --header")
    ap.add_argument("--keep-field", action="store_true",
                    help="leave the checksum field UNTOUCHED while the payload changes; violates "
                         "K by construction, so it is a control image, never a candidate")
    ap.add_argument("-o", "--out", type=Path, default=None, help="output path")
    args = ap.parse_args(argv)

    if not args.dat.is_file():
        print(f"fw-repack: no such file: {args.dat}", file=sys.stderr)
        return 1
    blob = args.dat.read_bytes()

    try:
        if args.list:
            describe(blob, str(args.dat))
            c = parse(blob)
            print()
            print("  container layout: 0x000 type · 0x004 model allowlist · "
                  f"0x{4 + len(c.code):03x} v1 · 0x{8 + len(c.code):03x} v2 · "
                  f"0x{12 + len(c.code):03x} field · 0x{16 + len(c.code):03x} device_type · "
                  f"0x{c.size:03x} payload")
            return 0

        if args.self_test:
            print(f"self-test on {args.dat}")
            print()
            return self_test(blob)

        if args.check:
            root = args.artifacts or (args.dat.parent.parent / "artifacts")
            return check_artifacts(blob, root, header=args.header)

        if args.verify:
            if not args.verify.is_file():
                print(f"fw-repack: no such file: {args.verify}", file=sys.stderr)
                return 1
            candidate = args.verify.read_bytes()
            problems = verify(blob, candidate)
            describe(blob, f"stock  : {args.dat}")
            print()
            describe(candidate, f"candidate: {args.verify}")
            print()
            if problems:
                print("VERDICT: unusable")
                for p in problems:
                    print(f"  - {p}")
                return 1
            print("VERDICT: holds — same K, field tracks the payload, header intact")
            print("         (this says the container arithmetic is consistent; it says")
            print("          nothing about whether a camera accepts or boots the image)")
            return 0

        changes: dict[int, bytes] = {}
        header_size = parse(blob).size
        for spec in args.write:
            off, data = parse_change(spec, header_size)
            changes[off] = data

        window: tuple[int, int] | None = None
        stub = b""
        if args.inject:
            if args.header and args.at is not None:
                raise Refused("give --header or --at, not both")
            if args.header is None and args.at is None:
                raise Refused("--inject needs --header (for FIRM_IMG_PROPS) or --at OFFSET")
            if args.header is not None:
                macros = read_header_macros(
                    args.header, ("FIRM_IMG_PROPS", "FIRM_IMG_PROPS_MAX"))
                site, cap = macros["FIRM_IMG_PROPS"], macros["FIRM_IMG_PROPS_MAX"]
            else:
                try:
                    site, cap = int(str(args.at), 0), None
                except ValueError:
                    raise Refused(f"--at {args.at!r} is not a number") from None
            if not args.inject.is_file():
                raise Refused(f"no such stub: {args.inject}")
            stub = args.inject.read_bytes()
            off, stored = injection_changes(blob, stub, site, cap)
            changes[off] = stored
            window = (off, off + len(stub))

        v1 = v2 = None
        if args.version_bump and args.set_version:
            raise Refused("choose --version-bump or --set-version, not both")
        if args.version_bump:
            c = parse(blob)
            if (c.version2 & 0xF0) > 0x90 or (c.version2 & 0x0F) > 9:
                # The container reads the minor as hex digits acting as decimals,
                # so 0x99 + 1 = 0x9a would display as "5.9a".
                raise Refused(f"minor 0x{c.version2:02x} is not decimal in hex; "
                              f"use --set-version instead")
            v2 = (c.version2 + 1) & MASK
        if args.set_version:
            v1, v2 = parse_version(args.set_version)

        if not (changes or v1 is not None or v2 is not None):
            raise Refused("nothing to do: pass --version-bump, --set-version, --write or --inject")

        if args.keep_field and not changes:
            raise Refused("--keep-field needs a payload edit (--write or --inject); a header-only "
                          "change with a stock field is the 5.58 case, already answered")

        out = apply(blob, changes, version1=v1, version2=v2, keep_field=args.keep_field)
        if window is not None:
            verify_injection(blob, out, window, stub)
    except Refused as exc:
        print(f"fw-repack: refused — {exc}", file=sys.stderr)
        return 1

    dest = args.out or args.dat.with_name(args.dat.stem + "-repacked.dat")
    if dest.resolve() == args.dat.resolve():
        print("fw-repack: refusing to overwrite the input image", file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(out)

    describe(blob, f"in  : {args.dat}")
    print()
    describe(out, f"out : {dest}")
    print()
    if window is not None:
        print(f"injected {len(stub)} B at payload 0x{window[0] - header_size:x}, stored XOR "
              f"0x{XOR:02x} — the file bytes are not the instructions")
    print(f"moved {len(diff_offsets(blob, out))} byte(s); verification ran before the write")
    if args.keep_field:
        print()
        print("!! --keep-field: the checksum field was NOT moved, so this image deliberately")
        print("   violates K. It asks the one question no rung has asked: does the body require")
        print("   the field to track the payload? It is a CONTROL — keep it out of artifacts/.")
    print()
    print("This file is an offline artifact. Installing it is the owner's decision")
    print("(G4, D075); recovery from a bricked X-T1 is still not reverse engineered by")
    print("anyone (F048 §3, G3). docs/FIRST-FLASH.md is the only sanctioned sequence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
