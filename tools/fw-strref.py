#!/usr/bin/env python3
"""fw-strref.py -- follow a string to the code that uses it, with a positive control.

WHY THIS TOOL EXISTS (read this before trusting any "0 references" answer)

Two earlier instruments claimed to answer "does anything reference this string" and both were
blind, which this project only found out afterwards:

  1. `FindUpdatePath.java` and `RangeRefs.java` ask Ghidra for references TO a data address.
     That only works when the containing program is loaded at its real base. For a region whose
     base is unsolved the answer is 0 whether or not references exist. Vacuous, not negative.

  2. A hand-rolled search for pc-relative `adr`/`ldr rd,[pc,#imm]` whose target IS the string.
     Measured on the main module -- 4 MiB of code, 23,000 printable strings -- that finds **2**
     string-landing instructions. ARM compilers do not put string addresses in instructions; they
     put them in a literal pool and load the ADDRESS from the pool, so the pc-relative target is
     the pool slot, never the string. Blind again, and the positive control is what showed it.

THE CHAIN THAT IS ACTUALLY SOUND, and its positive control

    string at payload offset s
      -> vaddr(s) = s + 0x0123ffb8            (base Confirmed for the main module, F014)
      -> every aligned dword in the image whose VALUE is vaddr(s)   <- the literal pool slot(s)
      -> every `ldr rd,[pc,#imm]` whose target is that slot         <- the code sites
      -> the nearest function prologue before a site

Positive control: the sqlite strings in the main module. `"UPDATE %Q.%s SET sql = ..."` at
payload 0xaf8854 has exactly one slot (0xaea714) and exactly one load site (0xaea604), which is
what a real literal-pool reference looks like. `--self-test` asserts that, and asserts that a
value that cannot be a vaddr returns nothing, so a green run means the chain can both fire and
stay quiet.

SCOPE, STATED RATHER THAN DISCOVERED LATER

  * The shared-base assumption (`vaddr = payload + 0x0123ffb8` for the WHOLE payload) is
    **Inferred**. It is exact for the main module; extending it outside is what makes a search
    for a non-module string meaningful at all, and F057 §3 records that a naive base scan to test
    it returned a plateau rather than a point, so the extension is not confirmed.
  * A string addressed by an OFFSET relative to a table base, or found by index, has no slot and
    this tool cannot see it. "No slot" means "not addressed absolutely", not "not used".
  * Coincidence rate matters: there are ~10.6M words, so a SPECIFIC vaddr appears by chance about
    0.25% of the time. ONE slot is weak evidence; several slots, or a slot whose load site is
    inside a function, is not.
  * A SITE IS NOT PROOF OF CODE. The second hop is an encoding match, and data matches `ldr
    rd,[pc,#imm]` encodings too. Measured: of the two "loaders" reported for the font table at
    0x82d7b0, Ghidra disassembles NOTHING at one of them (0x0194dae8; first instruction after it
    is 0x0194dc7c) -- it is a data word. Confirm a site with `DumpDisasm` before calling it code,
    which is what F058 does.
"""
import argparse
import struct
import sys

DELTA = 0x0123ffb8          # payload offset -> vaddr, Confirmed for the main module (F014)
MAIN_LO, MAIN_HI = 0x700000, 0xafd000
DEFAULT_PAYLOAD = "reverse-engineering/firmware/official/FWUP0005-payload-xor.bin"


def load_words(payload):
    data = open(payload, "rb").read()
    n = len(data) // 4
    return data, struct.unpack_from("<%dI" % n, data, 0)


def value_index(words):
    idx = {}
    for k, w in enumerate(words):
        idx.setdefault(w, []).append(k * 4)
    return idx


def is_prologue(w):
    return ((w & 0xFFFF0000) == 0xE92D0000 or w == 0xE52DB004
            or (w & 0xFFFFF000) == 0xE24DD000 or w == 0xE1A0C00D)


def function_start(words, off, limit=4000):
    """Nearest prologue-shaped word at or before `off`, within `limit` words.

    A HEURISTIC, and labelled as one: it can land on a prologue inside the real function when
    there is inline data above the site. It narrows the search; it does not identify a function.
    """
    k = off // 4
    while k > 0 and off // 4 - k <= limit:
        if is_prologue(words[k]):
            return k * 4
        k -= 1
    return None


def ldr_sites(words, slot, lo=None, hi=None):
    lo = 0 if lo is None else lo
    hi = len(words) * 4 if hi is None else hi
    out = []
    for k in range(lo // 4, min(hi // 4, len(words) - 1)):
        o = k * 4
        w = words[k]
        if (w >> 26) & 0x7 != 0b01:                  # single data transfer
            continue
        if ((w >> 16) & 0xF) != 0xF:                 # Rn must be pc
            continue
        if not ((w >> 24) & 1) or ((w >> 22) & 1):   # P=1, B=0
            continue
        imm = w & 0xFFF
        target = o + 8 + (imm if (w >> 23) & 1 else -imm)
        if target == slot:
            out.append((o, w, (w >> 12) & 0xF))
    return out


def resolve(words, idx, off, label):
    va = off + DELTA
    slots = idx.get(va, [])
    print(f"\n  {label}")
    print(f"    payload 0x{off:06x}  va 0x{va:08x}  slots: {len(slots)}")
    if not slots:
        print("    no absolute pointer holds this address -> either not addressed absolutely,")
        print("    or addressed relatively/by index, or the shared base does not reach it")
        return 0
    for p in slots:
        where = "main module" if MAIN_LO <= p < MAIN_HI else "OUTSIDE main module"
        sites = ldr_sites(words, p)
        print(f"    slot 0x{p:06x} [{where}]  ldr sites: {len(sites)}")
        for o, w, rd in sites[:6]:
            fs = function_start(words, o)
            fs_txt = f"function~0x{fs:06x}" if fs is not None else "function start not found"
            print(f"       site 0x{o:06x}  insn 0x{w:08x} -> r{rd}   {fs_txt}")
        if sites:
            print("       NOTE: an encoding match is not proof of code -- confirm with DumpDisasm;")
    return len(slots)


def self_test(payload):
    data, words = load_words(payload)
    idx = value_index(words)

    # positive control: a main-module string whose literal-pool reference is known
    control = 0xAF8854          # "UPDATE %Q.%s SET sql = ..."
    slots = idx.get(control + DELTA, [])
    assert slots, "self-test: known sqlite string has no slot -- the chain cannot fire"
    fired = sum(1 for p in slots if ldr_sites(words, p))
    assert fired, "self-test: slot found but no ldr site -- the second hop is broken"

    # negative control: a value that cannot plausibly be a vaddr
    assert not idx.get(0xDEADBEEF, []), "self-test: impossible value has slots"

    # the pc-relative blindness that motivated this tool: a string is NOT its own pc target
    text = data[control:control + 8]
    assert text.startswith(b"UPDATE"), f"self-test: control offset moved ({text!r})"
    hits = 0
    for k in range(len(words) - 1):
        o = k * 4
        w = words[k]
        if (w >> 26) & 0x7 == 0b01 and ((w >> 16) & 0xF) == 0xF and ((w >> 24) & 1):
            imm = w & 0xFFF
            if o + 8 + (imm if (w >> 23) & 1 else -imm) == control:
                hits += 1
    assert hits == 0, "self-test: expected zero pc-relative references to a pooled string"
    print(f"self-test: PASS -- {len(slots)} slot(s), {fired} site(s) for the control string;"
          f" 0 pc-relative (the blindness this replaces)")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("offsets", nargs="*", type=lambda s: int(s, 0),
                    help="payload offsets of strings to resolve")
    ap.add_argument("--payload", default=DEFAULT_PAYLOAD)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        self_test(args.payload)
        return 0
    if not args.offsets:
        ap.error("give at least one payload offset, or --self-test")

    data, words = load_words(args.payload)
    idx = value_index(words)
    total = 0
    for off in args.offsets:
        label = data[off:off + 40].split(b"\x00")[0].decode("latin-1")
        total += resolve(words, idx, off, repr(label))
    print(f"\n  slots found across {len(args.offsets)} anchor(s): {total}")
    print("  Read SCOPE in this file's header before calling a 0 a negative.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
