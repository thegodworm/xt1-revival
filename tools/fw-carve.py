#!/usr/bin/env python3
"""fw-carve.py — carve a byte range out of the de-obfuscated firmware payload.

Why carving at all: the payload is 42.6 MiB of which ~11.3 MiB is erased flash
(0xff) and most of the rest is not ARM code. Pointing Ghidra's auto-analysis at
the whole thing costs hours and produces mostly garbage functions over data.

Why the output is named with its source offset: the carve's file offset is the
ONLY thing that lets a Ghidra address be translated back to a payload offset,
and every finding in this repo is written in payload offsets. The name carries
it so a stray .bin can never become unattributable.

ADDRESSING (read this before quoting any address from Ghidra):

    UPDATED 2026-11-06 by F014 / D041. The main ARM module's real virtual base
    is now CONFIRMED:

        vaddr = payload_offset + 0x0123ffb8

    i.e. payload offset 0x00700000 loads at 0x0193ffb8, and the module spans
    roughly payload 0x00700000..0x00afc140. Two independent anchor types agree
    at 15.3x and 15.4x separation. Load a carve of THAT region at its real base,
    not at its payload offset: absolute pointers then resolve, and Ghidra can
    follow them (192043 instructions / 10455 functions, against 24216 / 1702
    under the old convention over a region 3.19x smaller).

    THE OLD CONVENTION still applies to every OTHER region of the payload, whose
    bases are NOT solved:

        load at base = payload offset, so Ghidra address == payload file offset.

    That is a DELIBERATE CONVENTION, NOT a claim about a real load address.
    Absolute pointers will NOT resolve under it and Ghidra will show them as
    unmapped. That is expected and is not evidence of a bad carve. Run
    `tools/fw-find-base.py` on the region to solve its base properly.

    Payload offsets remain this repo's lingua franca, because they stay correct
    regardless of whether a base is known (D041).

    Processor setting: ARM:LE:32:v5t. Measured on the boot ROM in F013 and then
    confirmed for the main module across its full 4 MiB in F014 -- no longer an
    inference carried over from a different image.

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
    # F014/D041: the main ARM module's real base is known. Tell the caller which
    # regime this particular carve falls under instead of always claiming unknown.
    MAIN_LO, MAIN_HI, MAIN_DELTA = 0x00700000, 0x00afc140, 0x0123ffb8
    if MAIN_LO <= a.start and a.end <= MAIN_HI + 0x1000:
        print(f"This range is inside the MAIN ARM MODULE, whose base is Confirmed (F014).")
        print(f"Load in Ghidra at base 0x{(a.start + MAIN_DELTA) & 0xFFFFFFFF:08x} "
              f"— a REAL virtual address, so absolute pointers resolve:")
        print(f"  -loader BinaryLoader -loader-baseAddr "
              f"{(a.start + MAIN_DELTA) & 0xFFFFFFFF:08x} -processor ARM:LE:32:v5t")
        print(f"  vaddr = payload_offset + 0x{MAIN_DELTA:08x}")
    else:
        print(f"This range is OUTSIDE the one module whose base is known.")
        print(f"Load in Ghidra at base 0x{a.start:08x} so that address == payload offset.")
        print("That base is a CONVENTION for traceability, not a real load address, so")
        print("absolute pointers will not resolve. Solve this region's base first with")
        print("  tools/fw-find-base.py <carve> --image-offset "
              f"0x{a.start:08x} --extent")


if __name__ == "__main__":
    main()
