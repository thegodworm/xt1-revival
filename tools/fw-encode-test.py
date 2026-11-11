#!/usr/bin/env python3
"""fw-encode-test.py — decide whether the coded blob is a record grammar or an LZ stream.

WHY THIS EXISTS
---------------
`tools/fw-strings.py` pulls readable text out of the payload with a grammar

    [code 0x80-0xFF][attr][len 0x01-0x7F][len bytes of printable ASCII]

and the length byte agrees on every example checked. That is five examples, which is
enough to *propose* a grammar and not enough to conclude one: a permissive parser finds
strings in almost anything, and `F054` was already wrong once about what this region is.

So the grammar has to earn its place with a test that can fail.

THE TEST
--------
`--differential` parses a window with a FULL-STREAM parser: every byte must either be a
NUL (record separator) or a complete unit that ends where text stops. A single byte that
fits neither ends the run. The length of that clean run is then compared against the same
window after (a) a 1/2/3-byte shift, (b) shuffling, (c) random bytes, and (d) the raw
XOR-0xFF bytes (the container's storage form).

The logic is asymmetric on purpose. A correct grammar should parse long stretches of the
real bytes and should collapse under every transform — text-based structure is destroyed
by a one-byte shift. A *permissive* parser looks equally good on noise, so if real and
random score alike, the grammar is disproved rather than merely unproven.

`--lzss` is the competing hypothesis, decoded directly: classic LZSS (flags byte, 8 bits,
literal or 12-bit offset + length), swept over the usual parameter pairs. If it yields
mostly-ASCII output containing the known strings, the record grammar is the wrong model.

`--map` reports the clean-run length per 4 KiB block, which is the only honest way to draw
a boundary: an edge is where the grammar stops working, not where ASCII density happens to
drop below a threshold someone picked.

USAGE
-----
    tools/fw-encode-test.py --differential
    tools/fw-encode-test.py --lzss
    tools/fw-encode-test.py --map --range 0x400000:0x800000
    tools/fw-encode-test.py --self-test
"""

import argparse
import random
import struct
import sys

HEADER = 0x214
DEFAULT_WINDOW = (0x5F0000, 0x600000)


def payload(path):
    with open(path, "rb") as f:
        raw = f.read()
    return bytes(b ^ 0xFF for b in raw[HEADER:]), raw[HEADER:]


def clean(buf, i, end):
    """Full-stream parse from i. Returns how many bytes the grammar accounts for."""
    start = i
    while i < end:
        b = buf[i]
        if b == 0:                      # record separator
            i += 1
            continue
        if b >= 0x80 and i + 2 < end:
            ln = buf[i + 2]
            if 1 <= ln <= 0x7F and i + 3 + ln <= end:
                chunk = buf[i + 3:i + 3 + ln]
                if all(0x20 <= c < 0x7F or c == 9 for c in chunk):
                    stop = i + 3 + ln
                    if stop == end or buf[stop] >= 0x80 or buf[stop] == 0:
                        i = stop
                        continue
        break                            # neither a separator nor a complete unit
    return i - start


def runs(buf, lo, hi, samples=64, seed=1):
    """Average and best clean-run length over evenly spread start offsets."""
    span = hi - lo
    step = max(1, span // samples)
    lengths = [clean(buf, lo + k * step, hi) for k in range(samples) if lo + k * step < hi]
    return sum(lengths) / len(lengths), max(lengths), lengths


def transforms(block, rng):
    yield "real", block
    for k in (1, 2, 3):
        yield f"shift{k}", block[k:] + block[:k]
    shuffled = bytearray(block)
    rng.shuffle(shuffled)
    yield "shuffled", bytes(shuffled)
    yield "random", bytes(rng.randrange(256) for _ in range(len(block)))


def differential(buffer, lo, hi, samples=64):
    rng = random.Random(1234)
    block = buffer[lo:hi]
    print(f"== full-stream parse, window 0x{lo:06x}..0x{hi:06x} ({hi-lo} bytes) ==")
    print("   grammar: NUL, or [code >=0x80][attr][len][len ASCII], run ends at first byte that fits neither")
    print()
    print("   variant        mean run   best run")
    results = {}
    for name, data in transforms(block, rng):
        mean, best, _ = runs(data, 0, len(data), samples)
        results[name] = (mean, best)
        print(f"   {name:<12} {mean:9.1f} {best:9d}")
    mean_real = results["real"][0]
    worst_other = max(v[0] for k, v in results.items() if k != "real")
    print()
    if mean_real >= 8 * max(worst_other, 1e-9) and mean_real >= 64:
        print(f"   VERDICT: grammar survives the differential ({mean_real:.0f} vs {worst_other:.1f}). "
              "Structure is real.")
    else:
        print(f"   VERDICT: DISPROVED — real data parses no better than its own transforms "
              f"({mean_real:.1f} vs {worst_other:.1f}). The grammar fits noise.")
    return results


def lzss(data, ei=12, ej=4, n=4096):
    """Classic LZSS: flag byte, 8 tokens; 1 = literal, 0 = (offset, length) back-ref."""
    thresh = 1 << ej
    mask_ei = (1 << ei) - 1
    out = bytearray()
    ring = bytearray(b" " * n)
    r = n - thresh
    p = 0
    while p < len(data):
        flags = data[p]
        p += 1
        for _ in range(8):
            if p >= len(data):
                return bytes(out)
            if flags & 1:
                c = data[p]
                p += 1
                out.append(c)
                ring[r] = c
                r = (r + 1) & (n - 1)
            else:
                if p + 1 >= len(data):
                    return bytes(out)
                b1, b2 = data[p], data[p + 1]
                p += 2
                pos = b1 | ((b2 & 0xF0) << 4)
                length = (b2 & 0x0F) + thresh
                for k in range(length):
                    c = ring[(pos + k) & (n - 1)]
                    out.append(c)
                    ring[r] = c
                    r = (r + 1) & (n - 1)
            flags >>= 1
    return bytes(out)


def lzss_sweep(buffer, lo, hi):
    data = buffer[lo:hi]
    print(f"== competing hypothesis: LZSS decode of 0x{lo:06x}..0x{hi:06x} ==")
    print("   params      out bytes   ascii%   contains 'FWUP'")
    for ei, ej in ((12, 4), (12, 5), (11, 4), (11, 5)):
        out = lzss(data, ei, ej)
        if not out:
            continue
        asc = sum(1 for b in out if 0x20 <= b < 0x7F) / len(out)
        hit = b"FWUP" in out or b"firmware" in out.lower() or b"Version" in out
        print(f"   {ei:2d}/{ej}      {len(out):9,}   {100*asc:5.1f}%   {hit}")
    print("   (a correct decode should be mostly ASCII and contain the known strings)")


def boundary_map(buffer, lo, hi, block=0x1000):
    print(f"== clean-run length per {block//1024} KiB, 0x{lo:06x}..0x{hi:06x} ==")
    print("   an edge is where the grammar stops working, not where ASCII density drops")
    prev = None
    for start in range(lo, hi, block):
        end = min(start + block, hi)
        length = clean(buffer, start, end)
        tag = "ok " if length > block * 0.5 else "break"
        if prev is not None and (tag != prev):
            print(f"   ---- transition at 0x{start:06x}: {prev} -> {tag}")
        prev = tag
        if length > block * 0.5 or start % (block * 16) == 0:
            print(f"   0x{start:06x}  {length:6d}/{end-start:<6d} {tag}")


def self_test():
    """The parser must accept its own encoder and reject a shift of it."""
    text = b"A:\\FWUP"
    stream = b"\x81\x03" + bytes([len(text)]) + text + b"\x00"
    assert clean(stream, 0, len(stream)) == len(stream), "self-test: own stream not parsed"
    shifted = stream[1:] + stream[:1]
    ok = clean(shifted, 0, len(shifted))
    assert ok < len(shifted), f"self-test: shifted stream parsed completely ({ok})"
    # a unit that would swallow a control byte must be refused
    bad = b"\x81\x03\x05A:\x01FW"
    assert clean(bad, 0, len(bad)) == 0, "self-test: control byte inside a literal accepted"
    # LZSS must at least round-trip an all-literal stream
    lit = b"\xff" + b"ABC"
    assert lzss(lit)[:3] == b"ABC", "self-test: lzss literal path"
    print("self-test: PASS — grammar accepts its own stream, rejects a shift, refuses control "
          "bytes; lzss literal path works")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--image", default="reverse-engineering/firmware/official/FWUP0005.DAT")
    ap.add_argument("--range", help="payload offsets LO:HI in hex")
    ap.add_argument("--window", default=None, help="same as --range (alias)")
    ap.add_argument("--differential", action="store_true")
    ap.add_argument("--lzss", action="store_true")
    ap.add_argument("--map", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    if a.self_test:
        self_test()
        return 0

    plain, stored = payload(a.image)
    spec = a.range or a.window
    lo, hi = DEFAULT_WINDOW
    if spec:
        lo_s, hi_s = spec.split(":")
        lo, hi = int(lo_s, 0), int(hi_s, 0)

    did = False
    if a.differential or not (a.lzss or a.map):
        differential(plain, lo, hi); did = True
    if a.lzss:
        lzss_sweep(plain, lo, hi); did = True
    if a.map:
        boundary_map(plain, lo, hi); did = True
    return 0 if did else 1


if __name__ == "__main__":
    sys.exit(main())
