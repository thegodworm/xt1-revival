#!/usr/bin/env python3
"""fw-code-map.py -- locate the ARM code regions in the firmware payload.

WHY THIS EXISTS

F014 solved the load base of ONE module (payload 0x00700000, base 0x0193ffb8) and
left "solve bases for the other modules" as the next action. That action has a
prerequisite nobody had done: the container has no module table (fw-unpack.py's
header documents the whole header -- there is no section directory), so "the other
modules" were never actually located. They were assumed to exist.

This tool locates code by measuring it, so the question "where are the other
modules" gets an answer from the image instead of from an assumption.

THE MEASURE, AND WHY IT IS THIS ONE

Three ARM idioms that compiled code emits constantly and that data emits rarely:

    e92d____   push {..., lr} / stmdb sp!, {...}   function entry
    e12fff1e   bx lr                               ARMv5T interworking return
    e52db004   str r11,[sp,#-4]!                   APCS frame-pointer prologue

Counted per 64 KiB bucket. A bucket at or above --threshold idioms is called code
and adjacent code buckets are merged into an island.

WHY NOT THE JUMP-TABLE SCAN (the mistake this tool was written to fix)

The obvious approach is to scan for fw-find-base.py's anchor, the
`ldrls pc,[pc,Rm,lsl #2]` switch dispatch (0x979FF10m). That was tried first and
it is WRONG IN BOTH DIRECTIONS, which is why this tool uses a different measure:

  - FALSE POSITIVES: of 133 raw pattern matches below payload 0x700000, only 3
    survived fw-find-base.py's structural validation. The rest are data bytes that
    happen to encode that instruction. The raw scan nominated
    0x00160000-0x00700000 as "module 2"; its idiom density is 136/MiB against the
    known module's 3815/MiB, i.e. it is data.
  - FALSE NEGATIVES, and this is the worse one: the head code region
    (0x40000-0xb0000) contains ZERO jump tables, so the scan did not see it at
    all. Small early-boot code need not contain a single dense switch.

An absence in a derived scan is not an absence in the image (D038).

THRESHOLD HONESTY (D033/D037)

--threshold is a CHOICE, not a measurement, and islands sitting on it are not
results. At the default of 20 per 64 KiB, three buckets (0x1d0000, 0x350000,
0x4b0000) land within 3 idioms of the cut while every island this tool is used to
make a claim about is 6x-18x above it. Those three are reported with a MARGINAL
tag rather than silently counted. Re-run with a couple of thresholds and quote a
boundary only if it does not move.

Read-only: opens the payload 'rb' and writes nothing.
"""

import argparse
import struct
import sys

BUCKET = 64 * 1024

PUSH_MASK = 0xFFFF0000
PUSH_VAL = 0xE92D0000
BX_LR = 0xE12FFF1E
FP_PROLOGUE = 0xE52DB004

DEFAULT_PAYLOAD = "reverse-engineering/firmware/official/FWUP0005-payload-xor.bin"


def idiom_count(buf, lo, hi):
    """ARM function-entry/exit idioms in buf[lo:hi], counted 4-aligned."""
    n = 0
    for i in range(lo, min(hi, len(buf)) - 3, 4):
        w = struct.unpack_from("<I", buf, i)[0]
        if (w & PUSH_MASK) == PUSH_VAL or w == BX_LR or w == FP_PROLOGUE:
            n += 1
    return n


def self_pointer_profile(buf, lo, hi):
    """Aligned words bucketed by top byte, excluding 0xE0-0xEF.

    The exclusion matters: 0xEx is the ARM 'always' condition code, so unconditional
    instructions dominate any raw word histogram of code and drown the pointers. The
    first attempt at a data-anchor base solve on the head region returned candidates
    like 0xe3452e9c -- those are MOVT/MSR encodings being differenced against code
    offsets, i.e. pure noise wearing a plausible-looking hex value.

    A module linked at a fixed base shows a spike in the top byte of its own address
    space. The known module does (0x01, thousands of words). Its absence is the
    measured reason a base cannot be anchored -- see F017.
    """
    counts = {}
    for i in range(lo, min(hi, len(buf)) - 3, 4):
        w = struct.unpack_from("<I", buf, i)[0]
        if w % 4 == 0 and 0x1000 <= w < 0xFFFFFFF0:
            tb = w >> 24
            if not (0xE0 <= tb <= 0xEF):
                counts[tb] = counts.get(tb, 0) + 1
    return counts


def main():
    ap = argparse.ArgumentParser(
        description="Locate ARM code islands in the Fujifilm firmware payload.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("--payload", default=DEFAULT_PAYLOAD)
    ap.add_argument("--threshold", type=int, default=20,
                    help="idioms per 64 KiB bucket to call it code (default 20)")
    ap.add_argument("--limit", type=lambda s: int(s, 0), default=None,
                    help="stop scanning at this payload offset (default: whole file)")
    ap.add_argument("--profile", action="store_true",
                    help="also print the self-pointer top-byte profile per island")
    args = ap.parse_args()

    try:
        with open(args.payload, "rb") as fh:
            buf = fh.read()
    except OSError as exc:
        sys.exit("cannot read payload: %s" % exc)

    end = len(buf) if args.limit is None else min(args.limit, len(buf))
    print("payload      : %s" % args.payload)
    print("size         : 0x%x (%.1f MiB), scanning to 0x%x" %
          (len(buf), len(buf) / 2 ** 20, end))
    print("threshold    : %d idioms per 64 KiB bucket (A CHOICE, not a measurement)"
          % args.threshold)

    buckets = [(lo, idiom_count(buf, lo, lo + BUCKET))
               for lo in range(0, end, BUCKET)]

    islands = []
    cur = None
    for lo, n in buckets:
        if n >= args.threshold:
            if cur is None:
                cur = [lo, lo + BUCKET, n, n]
            else:
                cur[1] = lo + BUCKET
                cur[2] += n
                cur[3] = min(cur[3], n)
        elif cur:
            islands.append(cur)
            cur = None
    if cur:
        islands.append(cur)

    print("\n%-25s %9s %8s %11s %s" %
          ("island (payload offsets)", "size", "idioms", "idioms/MiB", "tag"))
    total = 0
    for lo, hi, n, weakest in islands:
        mib = (hi - lo) / 2 ** 20
        # A bucket within 25% of the cut cannot carry a claim on its own.
        tag = "MARGINAL" if weakest < args.threshold * 1.25 else ""
        print("0x%08x-0x%08x %8.2fM %8d %11.0f %s" % (lo, hi, mib, n, n / mib, tag))
        total += hi - lo

    print("\ncode: %.2f MiB of %.1f MiB payload (%.1f%%)" %
          (total / 2 ** 20, len(buf) / 2 ** 20, 100 * total / len(buf)))
    print("Offsets are PAYLOAD offsets (D041), valid whether or not a base is known.")

    if args.profile:
        print("\nSelf-pointer profile -- top-byte buckets of aligned words, 0xEx excluded.")
        print("A module linked at a fixed base spikes in its own address space's top byte.")
        for lo, hi, _n, _w in islands:
            counts = self_pointer_profile(buf, lo, hi)
            top = sorted(counts.items(), key=lambda kv: -kv[1])[:4]
            shown = ", ".join("0x%02x......:%d" % (t, c) for t, c in top) or "(none)"
            print("  0x%08x-0x%08x  %s" % (lo, hi, shown))


if __name__ == "__main__":
    main()
