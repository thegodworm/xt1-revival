#!/usr/bin/env python3
"""fw-xref.py -- find references to an address or range in the firmware payload.

This tool only became possible once the main module's virtual base was solved
(F014). Before that, absolute pointers in the image resolved to nothing.

    vaddr = payload_offset + 0x0123ffb8     for the main ARM module
                                            (payload 0x700000..0xafd000)

TWO KINDS OF REFERENCE ARE SEARCHED, because missing one would turn a
"not referenced" answer into a false negative:

  1. ABSOLUTE pointers -- a 32-bit word whose value is the target vaddr.
     Covers literal pools, pointer tables, vtables, initialised data.

  2. PC-RELATIVE ADR -- `add rd,pc,#imm` / `sub rd,pc,#imm`. These never
     contain the target address, so search 1 cannot see them.

LIMITS, STATED RATHER THAN DISCOVERED LATER:

  * Only the main ARM module's base is known. A pointer to this target from a
    DIFFERENT module would be stored relative to that module's own base, so it
    would hold a different numeric value and this tool would not match it.
    "No references" therefore means "none from code whose base we know".
  * An address computed at runtime (base register plus a register index, or a
    value arriving as a function argument) is invisible to static search.
  * Search 2 reports raw encoding matches. Inside a data region, ordinary bytes
    match ADR encodings by chance; an ADR "reference" whose own location is in
    data is a false positive, and the output flags that.
"""
import argparse
import struct
import sys

MODULE_LO, MODULE_HI = 0x700000, 0xafd000
PAYLOAD_TO_VADDR = 0x0123ffb8


def ror32(imm, rot):
    return ((imm >> rot) | (imm << (32 - rot))) & 0xFFFFFFFF if rot else imm


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("payload")
    ap.add_argument("--off", type=lambda s: int(s, 0),
                    help="target as a payload offset")
    ap.add_argument("--vaddr", type=lambda s: int(s, 0),
                    help="target as a virtual address")
    ap.add_argument("--len", type=lambda s: int(s, 0), default=4,
                    help="length of the target range in bytes (default 4)")
    ap.add_argument("--max", type=int, default=40, help="max hits to print per kind")
    args = ap.parse_args()

    if (args.off is None) == (args.vaddr is None):
        ap.error("give exactly one of --off or --vaddr")

    data = open(args.payload, "rb").read()
    lo_off = args.off if args.off is not None else args.vaddr - PAYLOAD_TO_VADDR
    hi_off = lo_off + args.len
    lo_va, hi_va = lo_off + PAYLOAD_TO_VADDR, hi_off + PAYLOAD_TO_VADDR

    print(f"target : payload 0x{lo_off:08x}..0x{hi_off:08x}  "
          f"vaddr 0x{lo_va:08x}..0x{hi_va:08x}")
    print(f"content: {data[lo_off:lo_off + 32]!r}\n")

    n = len(data) // 4
    words = struct.unpack_from("<%dI" % n, data, 0)

    abs_hits = [(i * 4, words[i]) for i in range(n) if lo_va <= words[i] < hi_va]
    print(f"== absolute pointers to the target: {len(abs_hits)} ==")
    for off, val in abs_hits[:args.max]:
        inmod = MODULE_LO <= off < MODULE_HI
        where = "in main module" if inmod else "OUTSIDE main module -> different base, likely coincidence"
        print(f"  at payload 0x{off:08x} -> 0x{val:08x} (target+{val - lo_va})  [{where}]")
    if len(abs_hits) > args.max:
        print(f"  ... {len(abs_hits) - args.max} more")

    adr_hits = []
    for i in range(MODULE_LO // 4, min(MODULE_HI // 4, n)):
        w = words[i]
        pc = i * 4 + 8
        if (w & 0x0FFF0000) == 0x028F0000:        # add rd,pc,#imm
            tgt = pc + ror32(w & 0xFF, ((w >> 8) & 0xF) * 2)
        elif (w & 0x0FFF0000) == 0x024F0000:      # sub rd,pc,#imm
            tgt = pc - ror32(w & 0xFF, ((w >> 8) & 0xF) * 2)
        else:
            continue
        if lo_off <= tgt < hi_off:
            adr_hits.append((i * 4, tgt))
    print(f"\n== PC-relative ADR to the target: {len(adr_hits)} ==")
    for off, tgt in adr_hits[:args.max]:
        suspect = " [SUSPECT: this location is itself inside the target range," \
                  " so it is data matching an ADR encoding by chance]" \
            if lo_off <= off < hi_off else ""
        print(f"  at payload 0x{off:08x} -> 0x{tgt:08x}{suspect}")

    real_adr = [h for h in adr_hits if not lo_off <= h[0] < hi_off]
    print(f"\n== SUMMARY ==")
    print(f"  absolute refs from inside the main module : "
          f"{sum(1 for o, _v in abs_hits if MODULE_LO <= o < MODULE_HI)}")
    print(f"  ADR refs not self-contained in the target : {len(real_adr)}")
    if not any(MODULE_LO <= o < MODULE_HI for o, _v in abs_hits) and not real_adr:
        print("  -> No reference found from code whose base is known.")
        print("     Read the LIMITS in this file's header before calling it unreferenced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
