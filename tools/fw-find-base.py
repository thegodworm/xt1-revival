#!/usr/bin/env python3
"""fw-find-base.py -- solve the virtual load base of the ARM32 firmware payload.

THE PROBLEM

Every carve in this repo was loaded in Ghidra at base = its payload file offset.
That is a traceability convention, not the firmware's real virtual base (see
fw-carve.py's header). Under a wrong base, absolute pointers inside the image
point at unmapped memory, so the natural reverse-engineering move -- find a
string, follow its references -- cannot work. F011's leads all terminated there.

THE METHOD, AND WHY IT IS AN EXACT CONSTRAINT RATHER THAN A FIT

An ARM compiler emits a dense `switch` as:

    cmp     Rn, #N
    ldrls   pc, [pc, Rn, lsl #2]     <- indexed load into PC
    b       <default>                <- PC-RELATIVE, so base-INDEPENDENT
    .word   target0 ... targetN      <- ABSOLUTE, so base-DEPENDENT

Both halves of the equation are in the image, and one of them is already in the
coordinate system we want. Compilers routinely aim unused table slots at the
same default label, so whenever a table entry *is* the default case:

    base = entry_value - default_target_offset

There is no inference step: it is subtraction between two measured quantities.
Each table that does this votes once, independently of every other table.

WHY THE VOTE IS NOT THE WHOLE ANSWER (D039)

Entries that are *not* the default case also vote, and they vote wrong -- near
the true base but not on it. So the vote has a loud peak and a skirt of noise,
and the peak alone is one anchor of one kind. This tool therefore also runs a
second, structurally independent anchor of a different kind:

    FUNCTION-POINTER ANCHOR: under the correct base, words that are function
    pointers land on offsets whose instruction is a function prologue. Under a
    base wrong by 4 or 8 bytes they land mid-prologue, which is a different
    instruction. This test knows nothing about jump tables.

Convergence of the two is the result. Where a test does NOT discriminate, this
tool says so rather than quietly counting it as support -- see the in-image
range test and the string anchor, both reported, both unable to separate
nearby candidates.

D037 applies to the extent scan: it reports what stopped the walk.
"""
import argparse
import collections
import struct
import sys

LDR_PC_MASK, LDR_PC_SIG = 0x0FFFFFF0, 0x079FF100   # LDR pc,[pc,Rm,lsl #2]
CMP_IMM_MASK, CMP_IMM_SIG = 0x0FF0F000, 0x03500000  # CMP Rn,#imm
BRANCH_MASK, BRANCH_SIG = 0x0F000000, 0x0A000000    # B <label>


def sx24(v):
    return v - (1 << 24) if v & 0x800000 else v


def ror32(imm, rot):
    return ((imm >> rot) | (imm << (32 - rot))) & 0xFFFFFFFF if rot else imm


def find_jump_tables(words, max_entries=64):
    """Return ([(ldr_off, count, default_off, entries)], rejection_counter)."""
    n = len(words)
    tables, rejected = [], collections.Counter()
    for i in range(1, n):
        w = words[i]
        if (w & LDR_PC_MASK) != LDR_PC_SIG:
            continue
        rm = w & 0xF
        c = words[i - 1]
        if (c & CMP_IMM_MASK) != CMP_IMM_SIG or ((c >> 16) & 0xF) != rm:
            rejected["no CMP bound-check on the same register"] += 1
            continue
        count = ror32(c & 0xFF, ((c >> 8) & 0xF) * 2) + 1
        if not 1 <= count <= max_entries:
            rejected["entry count out of plausible range"] += 1
            continue
        if i + 1 >= n:
            rejected["truncated at image end"] += 1
            continue
        b = words[i + 1]
        if (b & BRANCH_MASK) != BRANCH_SIG:
            rejected["no default branch between LDR and table"] += 1
            continue
        default_off = (i * 4 + 4) + 8 + (sx24(b & 0xFFFFFF) << 2)
        if i + 2 + count > n:
            rejected["table would run past image end"] += 1
            continue
        tables.append((i * 4, count, default_off, list(words[i + 2:i + 2 + count])))
    return tables, rejected


def is_prologue(w):
    """Instruction shapes that begin an APCS function and little else."""
    return ((w & 0xFFFF0000) == 0xE92D0000      # push {..., lr}
            or w == 0xE52DB004                  # str r11,[sp,#-4]!
            or (w & 0xFFFFF000) == 0xE24DD000   # sub sp,sp,#imm
            or w == 0xE1A0C00D)                 # mov r12,sp


def prologue_anchor(words, size, base):
    n = len(words)
    in_range = hits = 0
    for w in words:
        o = (w - base) & 0xFFFFFFFF
        if o < size and o % 4 == 0:
            in_range += 1
            if is_prologue(words[o // 4]):
                hits += 1
    chance = sum(1 for w in words if is_prologue(w)) / n
    expected = in_range * chance
    return hits, (hits / expected if expected else 0.0)


def string_anchor(data, size, base, words):
    hits = 0
    for w in words:
        o = (w - base) & 0xFFFFFFFF
        if not 0 < o < size or data[o - 1] != 0:
            continue
        j = o
        while j < size and 0x20 <= data[j] < 0x7F:
            j += 1
        if j - o >= 4 and j < size and data[j] == 0:
            hits += 1
    return hits


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", help="raw image (a carve, or the whole payload)")
    ap.add_argument("--image-offset", type=lambda s: int(s, 0), default=0,
                    help="payload offset of byte 0 of this image (default 0)")
    ap.add_argument("--max-entries", type=int, default=64)
    ap.add_argument("--extent", action="store_true",
                    help="also map how far the agreeing tables reach")
    args = ap.parse_args()

    data = open(args.image, "rb").read()
    size = len(data)
    words = list(struct.unpack_from("<%dI" % (size // 4), data, 0))

    print(f"image        : {args.image}")
    print(f"size         : 0x{size:x} ({size} bytes)")
    print(f"image offset : 0x{args.image_offset:08x}  (payload offset of byte 0)")

    tables, rejected = find_jump_tables(words, args.max_entries)
    print("\n== jump-table scan ==")
    print(f"  usable tables : {len(tables)}")
    for reason, c in sorted(rejected.items(), key=lambda kv: -kv[1]):
        print(f"  rejected {c:6d} : {reason}")
    if not tables:
        print("\nVERDICT: no usable tables found. Nothing concluded.")
        return 1

    votes = collections.Counter()
    for _off, _cnt, default_off, entries in tables:
        for e in entries:
            votes[(e - default_off) & 0xFFFFFFFF] += 1
    top = votes.most_common(8)
    winner, wvotes = top[0]
    runner = top[1][1] if len(top) > 1 else 0

    print("\n== ANCHOR 1 (code): base = table_entry - pc_relative_default ==")
    for base, c in top:
        print(f"  0x{base:08x} {c:6d} votes")
    ratio = wvotes / runner if runner else float("inf")
    print(f"  peak / next-highest = {wvotes}/{runner} = {ratio:.1f}x")

    print("\n== NON-DISCRIMINATING check, reported so it is not mistaken for support ==")
    for base, _c in top[:4]:
        ok = sum(1 for _o, _n, _d, ents in tables
                 if all(((e - base) & 0xFFFFFFFF) % 4 == 0
                        and ((e - base) & 0xFFFFFFFF) < size for e in ents))
        print(f"  0x{base:08x}: {ok}/{len(tables)} tables have every entry 4-aligned and in-image")
    print("  Any candidate offset by a multiple of 4 passes this. It confirms the")
    print("  NEIGHBOURHOOD only and cannot choose between nearby candidates.")

    print("\n== ANCHOR 2 (data): do pointer-shaped words land on function prologues? ==")
    print("  independent of jump tables; sensitive to a 4-byte error")
    best = None
    for delta in (-0x10, -0xC, -8, -4, 0, 4, 8, 0xC, 0x10):
        base = (winner + delta) & 0xFFFFFFFF
        hits, rat = prologue_anchor(words, size, base)
        mark = "   <- anchor 1's answer" if delta == 0 else ""
        print(f"  0x{base:08x} {hits:7d} hits {rat:8.1f}x chance{mark}")
        if best is None or hits > best[1]:
            best = (base, hits, rat)

    print("\n== string anchor (reported; it does NOT discriminate on this image) ==")
    for delta in (-8, -4, 0, 4, 8):
        base = (winner + delta) & 0xFFFFFFFF
        print(f"  0x{base:08x}: {string_anchor(data, size, base, words):6d} words hit a string start")
    print("  Counts are comparable across candidates, i.e. at this image's noise")
    print("  floor. Neighbourhood evidence only.")

    agree = best[0] == winner
    print("\n== RESULT ==")
    print(f"  anchor 1 (code, jump tables)       : 0x{winner:08x}")
    print(f"  anchor 2 (data, function pointers) : 0x{best[0]:08x} ({best[2]:.1f}x chance)")
    print(f"  two independent anchors agree      : {'YES' if agree else 'NO'}")
    print(f"\n  vaddr of image byte 0   = 0x{winner:08x}")
    print(f"  payload offset -> vaddr : add 0x{(winner - args.image_offset) & 0xFFFFFFFF:08x}")
    if not agree:
        print("\n  Anchors disagree. This is NOT a result. Do not quote a base from this run.")
        return 1

    if args.extent:
        print("\n== extent of agreement (D037: say what stopped the walk) ==")
        hit = [off for off, _n, d, ents in tables
               if any(((e - d) & 0xFFFFFFFF) == winner for e in ents)]
        lo, hi = min(hit), max(hit)
        print(f"  tables voting for this base : {len(hit)}/{len(tables)}")
        print(f"  payload offsets             : 0x{lo + args.image_offset:08x} .. "
              f"0x{hi + args.image_offset:08x}")
        print(f"  virtual addresses           : 0x{(lo + winner) & 0xFFFFFFFF:08x} .. "
              f"0x{(hi + winner) & 0xFFFFFFFF:08x}")
        print("  This is where code CONTAINING SWITCH TABLES was found. It is a FLOOR")
        print("  on the module's extent, not its boundary: straight-line code or data")
        print("  at either end is invisible to this scan.")
        print(f"  Tables NOT voting for it    : {len(tables) - len(hit)} -- expected, since only")
        print("  a table that aims some slot at its own default label can vote at all.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
