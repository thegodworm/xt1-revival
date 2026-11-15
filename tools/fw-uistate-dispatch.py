#!/usr/bin/env python3
"""
fw-uistate-dispatch.py — locate the UI-state dispatcher and its per-slot tables.

WHAT IT DOES
------------
The 407-slot UI-state enum (F010/F011) names a screen per slot (ISOMENU=10,
DRVMENU=22, ...). F014 found ZERO references to those *names* (string addresses).
This tool looks for the other addressing mode: a function called with the slot
NUMBER as its first argument (r0), which then indexes parallel per-slot tables.

It operates on the relocated main module at its true base 0x0193ffb8 (F014), so
every address it prints is a real virtual address a Ghidra import at that base
agrees with.

METHOD, AND ITS LIMITS
----------------------
- A "call with a literal index" is: a `bl TARGET` whose r0 was last set by
  `mov r0,#imm` (ARM dp-imm, e3a00xxx) or `movw r0,#imm16` (e300_0xxx), scanning
  back up to 5 instructions and stopping at any branch or any other write to r0.
  This is a back-scan heuristic (D045-class): it UNDER-counts, because a caller
  that computes the index in a register is invisible to it. It does not
  over-attribute: a clobbered r0 ends the scan.
- "Table of code pointers" means a word in [base, base+module_size) and 4-aligned.
  That is the same anchor family F014/F017 used; it is Observed, not proof of a
  function (a Ghidra prologue check is the confirming step, per F058).

So this tool NOMINATES a dispatcher and tables; the finding that cites it must
carry a Ghidra disassembly of the function body (F058's rule). See F068.

USAGE
-----
  python3 -I tools/fw-uistate-dispatch.py \
      reverse-engineering/firmware/official/module-0x0193ffb8-main-app.bin

Run with -I: it reads an untrusted binary path as argv, imports nothing from cwd.
"""
import struct, sys, collections

BASE = 0x0193ffb8
ENUM_TSV_DEFAULT = "reverse-engineering/reports/ui-state-enum-407.tsv"
# Slots named in the owner's request (dial / erase / album), by F011 offsets.
WATCH = {
    0: "RECSTART", 10: "ISOMENU", 22: "DRVMENU", 39: "PANORAMASTART",
    53: "CAFCONTINUOUS", 54: "ADVFILTER", 96: "PLAYSTART", 97: "PLAYMODE",
    131: "DIRECTERASE", 138: "ERASEMODE", 231: "PLAYMENU", 257: "DRVBKT",
    261: "MODE_SELECT",
}


def ror(v, r):
    return ((v >> r) | (v << (32 - r))) & 0xFFFFFFFF


def set_r0_imm(x):
    """Return the immediate if x sets r0 to a constant, else None."""
    if (x & 0xFFFF0000) == 0xE3A00000:                 # mov  r0,#imm (rotated)
        return ror(x & 0xFF, 2 * ((x >> 8) & 0xF))
    if (x & 0xFFF0F000) == 0xE3000000 and ((x >> 12) & 0xF) == 0:  # movw r0,#imm16
        return ((x >> 4) & 0xF000) | (x & 0xFFF)
    return None


def find_dispatchers(w, n):
    """Rank call targets by how many distinct in-range literal indices reach them."""
    by_target = collections.defaultdict(lambda: collections.Counter())
    total = collections.Counter()
    for i in range(n):
        x = w[i]
        if (x & 0xFF000000) != 0xEB000000:              # bl only
            continue
        off = x & 0xFFFFFF
        off -= 0x1000000 if off & 0x800000 else 0
        t = i + 2 + off
        if not (0 <= t < n):
            continue
        total[t] += 1
        for j in range(i - 1, max(i - 6, -1), -1):
            y = w[j]
            if (y & 0x0E000000) == 0x0A000000:          # branch: stop
                break
            v = set_r0_imm(y)
            if v is not None:
                if v <= 406:
                    by_target[t][v] += 1
                break
            if (y & 0x0C000000) == 0 and ((y >> 12) & 0xF) == 0:  # r0 clobbered
                break
    ranked = sorted(by_target.items(), key=lambda kv: len(kv[1]), reverse=True)
    return ranked, total


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: fw-uistate-dispatch.py <main-module.bin>")
    d = open(sys.argv[1], "rb").read()
    n = len(d) // 4
    w = struct.unpack("<%dI" % n, d[: n * 4])
    lo, hi = BASE, BASE + len(d)

    ranked, total = find_dispatchers(w, n)
    print("# candidate UI-state dispatchers (functions fed the slot number in r0)")
    print("# vaddr        distinct_idx  total_calls  watch-slots seen as literal arg")
    for t, cnt in ranked[:6]:
        va = BASE + 4 * t
        seen = [WATCH[s] for s in WATCH if cnt.get(s)]
        print("  0x%08x  %4d          %4d         %s"
              % (va, len(cnt), total[t], ", ".join(seen)))

    # Detail the top candidate: its literal-index call sites for watched slots.
    if ranked:
        t, cnt = ranked[0]
        print("\n# top candidate 0x%08x — literal dispatch sites for watched slots"
              % (BASE + 4 * t))
        for s in sorted(WATCH):
            print("  slot %3d %-14s : %d literal site(s)"
                  % (s, WATCH[s], cnt.get(s, 0)))

    # The six table bases the top dispatcher loads are hard-coded in F068; this
    # tool reports whichever consecutive-code-pointer tables of length ~407 exist,
    # so a different build can be re-anchored.
    print("\n# 407-length-ish runs of in-range 4-aligned code pointers (table candidates)")
    runs = []
    start = None
    for i in range(n):
        ok = lo <= w[i] < hi and not (w[i] & 3)
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            if i - start >= 300:
                runs.append((i - start, start))
            start = None
    for ln, st in sorted(runs, reverse=True)[:8]:
        distinct = len(set(w[st:st + ln]))
        print("  0x%08x  len=%d  distinct=%d" % (BASE + 4 * st, ln, distinct))


if __name__ == "__main__":
    main()
