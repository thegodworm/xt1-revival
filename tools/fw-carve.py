#!/usr/bin/env python3
"""fw-carve.py — carve a byte range out of the de-obfuscated firmware payload.

Why carving at all: the payload is 42.6 MiB of which ~11.3 MiB is erased flash
(0xff) and most of the rest is not ARM code. Pointing Ghidra's auto-analysis at
the whole thing costs hours and produces mostly garbage functions over data.

Why the output is named with its source offset: the carve's file offset is the
ONLY thing that lets a Ghidra address be translated back to a payload offset,
and every finding in this repo is written in payload offsets. The name carries
it so a stray .bin can never become unattributable.

ADDRESSING CONVENTION (read this before quoting any address from Ghidra):

    The carve is intended to be loaded in Ghidra at base = its payload offset,
    so that  Ghidra address == payload file offset.

    That is a DELIBERATE CONVENTION, NOT A CLAIM ABOUT THE REAL LOAD ADDRESS.
    The firmware's true virtual base is UNKNOWN. Absolute pointers inside the
    image will therefore NOT resolve under this convention, and Ghidra will show
    them as unmapped. That is expected and is not evidence of a bad carve.

    NOTE (2026-11-06): this file and the carve it produced are the surviving
    output of a run that was cancelled mid-analysis. Its docstring referred to a
    finding "F013" on the base-address question. That finding was never written,
    and the number has since been used for something else entirely -- the boot
    ROM capture and the ARM32 architecture result. So do not read "F013"
    anywhere in this repo as being about base addresses: the base address is
    still an open TASKS item, nothing in the repo depends on it, and no finding
    currently addresses it.

    What F013 DOES give this tool: a processor setting for the import that is
    measured rather than guessed -- but measured on the BOOT ROM, which is a
    separate image at a known real address. Whether the main application shares
    that core is Inferred, not Confirmed, and the carve load is the test.

Read-only by design: cannot write to the payload, and refuses to overwrite.
"""
import argparse
import hashlib
import os
import sys

DEFAULT_PAYLOAD = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "reverse-engineering", "firmware", "official", "FWUP0005-payload-xor.bin")


def anint(s):
    return int(s, 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("start", type=anint, help="payload offset to carve from, e.g. 0x700000")
    ap.add_argument("end", type=anint, help="payload offset to carve to (exclusive)")
    ap.add_argument("-o", "--output", help="output path (default: derived from range)")
    ap.add_argument("--payload", default=DEFAULT_PAYLOAD)
    ap.add_argument("--force", action="store_true", help="allow overwriting the output")
    a = ap.parse_args()

    if a.end <= a.start:
        sys.exit("fw-carve: end must be greater than start")

    payload = os.path.abspath(a.payload)
    if not os.path.exists(payload):
        sys.exit(f"fw-carve: payload not found: {payload}\n"
                 f"  re-derive it with tools/fw-unpack.py (see firmware/official/README.md)")

    size = os.path.getsize(payload)
    if a.end > size:
        sys.exit(f"fw-carve: end 0x{a.end:x} is past the payload end 0x{size:x}")

    out = a.output or os.path.join(os.path.dirname(payload),
                                   f"carve-0x{a.start:08x}-0x{a.end:08x}.bin")
    if os.path.exists(out) and not a.force:
        sys.exit(f"fw-carve: refusing to overwrite {out} (use --force)")

    with open(payload, "rb") as f:
        f.seek(a.start)
        data = f.read(a.end - a.start)

    if len(data) != a.end - a.start:
        sys.exit(f"fw-carve: short read: wanted {a.end - a.start}, got {len(data)}")

    # A carve that is entirely erased flash or entirely one byte value is almost
    # certainly a wrong range. Report it rather than hand over a useless file,
    # because a same-sized file is exactly what a correct and an incorrect carve
    # have in common. (D039)
    distinct = len(set(data))
    with open(out, "wb") as f:
        f.write(data)

    print(f"payload : {payload}")
    print(f"range   : 0x{a.start:08x}..0x{a.end:08x}  ({len(data)} bytes, {len(data)/1048576:.2f} MiB)")
    print(f"output  : {out}")
    print(f"sha256  : {hashlib.sha256(data).hexdigest()}")
    print(f"distinct byte values: {distinct}/256")
    if distinct < 4:
        print("WARNING: fewer than 4 distinct byte values — this range is almost")
        print("         certainly erased flash or padding, not a module.")
    print()
    print(f"Load in Ghidra at base 0x{a.start:08x} so that address == payload offset.")
    print("That base is a CONVENTION for traceability. The real load address is UNKNOWN.")


if __name__ == "__main__":
    main()
