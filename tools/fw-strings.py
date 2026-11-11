#!/usr/bin/env python3
"""fw-strings.py — recover the firmware's tokenised strings, which `strings` cannot see.

WHY THIS EXISTS
---------------
`grep -a FWUP` on the payload finds nothing, yet the updater's own card path is in there.
The messages live in a small byte format:

    80-FF            a code
    [attr]           one attribute byte
    [len]            one length byte (0x01-0x7F)
    [len bytes]      the literal text, printable ASCII

so the byte stream for one template reads

    {81:03}A:\\FWUP{a4:73}1.DAT{86:85}

where `{..}` is a code carrying its attribute and `A:\\FWUP` / `1.DAT` are literals. Codes
of two bytes also exist (`{86:85}` above has no literal). Because text is interleaved with
codes, plain `strings` yields fragments like `indershutter:CLOSE` (the tail of
`findershutter:CLOSE`) and no message can be grepped whole.

WHAT IT IS NOT
--------------
A specification — and, since F056, not even a supported one. `tools/fw-encode-test.py` ran a
full-stream parse and the grammar FAILED: it does not parse the `A:\\FWUP` record from that
record's own start (0 of 135 bytes), and real data scores worse than a two-byte shift of itself.
The text this tool prints is genuinely in the file, but the *alignment* it finds is chosen by the
scanner, so treat the output as a SCRAPER's harvest, not as evidence about the encoding.

What remains true: every code is printed, nothing is silently dropped. So:

  * every code is printed, never dropped, so a reader can see what was not understood;
  * `--stats` reports how much of a region looked like text, so a sparse result is visible
    as sparse rather than looking like the whole truth;
  * a `·` in the output is a non-printable byte that the parser could not explain.

Anything printed here is a candidate template until a message is matched against behaviour
observed on the camera.

USAGE
-----
    tools/fw-strings.py --records --find fwup,version     # templates mentioning either
    tools/fw-strings.py --records --range 0x5fc6db:0x5fc800
    tools/fw-strings.py --runs                            # literal runs only
    tools/fw-strings.py --whole --stats                   # all 42.6 MB (slow)
    tools/fw-strings.py --self-test

The container is a 0x214-byte header followed by the payload stored XOR 0xFF. Offsets
printed are PAYLOAD offsets, so they can be handed straight to tools/fw-carve.py and to
Ghidra (load at base = payload offset, the convention every carve in this repo uses).
"""

import argparse
import sys

HEADER = 0x214
DEFAULT_RANGE = (0x5F0000, 0x620000)   # the message/UI table holding A:\FWUP and friends
CODE_MIN = 0x80
LEN_MIN, LEN_MAX = 1, 0x7F


def payload(path):
    with open(path, "rb") as f:
        raw = f.read()
    return bytes(b ^ 0xFF for b in raw[HEADER:])


def printable(b):
    # ASCII only. Allowing high bytes inside a literal made an early version accept the
    # code bytes themselves as text: 762,775 "strings" over the payload, nearly all noise.
    return 0x20 <= b < 0x7F or b == 0x09


def literal_at(buf, i):
    """If a code at i is followed by a literal run, return (attr, text, next_index)."""
    n = len(buf)
    if i + 2 >= n:
        return None
    length = buf[i + 2]
    end = i + 3 + length
    if not (LEN_MIN <= length <= LEN_MAX) or end > n:
        return None
    chunk = buf[i + 3:end]
    if not all(printable(c) for c in chunk):
        return None
    # A run must end where text stops. If the next byte is ordinary text the parse was
    # mid-word and this code is not a header.
    if end < n and buf[end] < CODE_MIN and buf[end] != 0:
        return None
    return buf[i + 1], chunk.decode("latin-1"), end


def decode_record(rec):
    """Turn one NUL-delimited record into text, keeping every code as {code:attr}."""
    out, i, n = [], 0, len(rec)
    while i < n:
        b = rec[i]
        if b >= CODE_MIN:
            lit = literal_at(rec, i)
            if lit:
                attr, text, i = lit
                out.append("{%02x:%02x}" % (b, attr))
                out.append(text)
                continue
            attr = rec[i + 1] if i + 1 < n else 0
            out.append("{%02x:%02x}" % (b, attr))
            i += 2
            continue
        out.append(chr(b) if printable(b) else "·")
        i += 1
    return "".join(out)


def ascii_score(rec):
    return sum(1 for c in rec if printable(c)) / max(1, len(rec))


def records(buf, base):
    """Yield (offset, decoded, ascii_fraction) for each NUL-delimited record."""
    start = None
    for i, b in enumerate(buf):
        if b == 0:
            if start is not None and i > start:
                rec = buf[start:i]
                yield base + start, decode_record(rec), ascii_score(rec)
            start = None
        elif start is None:
            start = i
    if start is not None and start < len(buf):
        rec = buf[start:]
        yield base + start, decode_record(rec), ascii_score(rec)


def runs(buf, base):
    """Yield (offset, text, code, attr) for literal runs alone, ignoring records."""
    i, n = 0, len(buf)
    while i < n:
        if buf[i] >= CODE_MIN:
            lit = literal_at(buf, i)
            if lit:
                attr, text, i = lit
                yield base + i - len(text) - 3 + 3, text, buf[i - len(text) - 3], attr
                continue
        i += 1


def self_test():
    """The parser must round-trip a stream built from its own grammar.

    Without this, "it found strings" is only a claim about the parser. The two-byte code
    and the NUL boundary are tested too, because both are where an earlier version broke.
    """
    stream = (b"\x81\x03\x07A:\\FWUP" + b"\xa4\x73\x051.DAT" + b"\x86\x85" + b"\x00"
              + b"\x81\x49\x02LX" + b"\x00")
    got = list(records(stream, 0))
    assert len(got) == 2, f"expected 2 records, got {len(got)}: {got}"
    assert got[0][1] == "{81:03}A:\\FWUP{a4:73}1.DAT{86:85}", got[0][1]
    assert got[1][1] == "{81:49}LX", got[1][1]
    # A run that would swallow a NUL or a control byte must not be accepted.
    assert literal_at(b"\x81\x03\x07A:\x00FWUP", 0) is None
    print("self-test: PASS — record decode, two-byte code, NUL boundary, control-byte refusal")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recover tokenised strings from the firmware image.")
    ap.add_argument("--image", default="reverse-engineering/firmware/official/FWUP0005.DAT")
    ap.add_argument("--range", help="payload offsets LO:HI in hex, e.g. 0x5f0000:0x620000")
    ap.add_argument("--whole", action="store_true", help="parse the entire payload (slow)")
    ap.add_argument("--records", action="store_true", help="decode whole NUL-delimited records (default)")
    ap.add_argument("--runs", action="store_true", help="literal runs only")
    ap.add_argument("--find", help="comma-separated case-insensitive substrings")
    ap.add_argument("--min-score", type=float, default=0.55,
                    help="minimum fraction of printable bytes for a record to be shown")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    if a.self_test:
        self_test()
        return 0

    plain = payload(a.image)
    if a.whole:
        lo, hi = 0, len(plain)
    elif a.range:
        lo_s, hi_s = a.range.split(":")
        lo, hi = int(lo_s, 0), int(hi_s, 0)
    else:
        lo, hi = DEFAULT_RANGE
    buf = plain[lo:hi]

    needles = [n.strip().lower() for n in a.find.split(",")] if a.find else []

    if a.runs:
        rows = [(off, text, f"code {code:02x}/{attr:02x}") for off, text, code, attr in runs(buf, lo)
                if not needles or any(nd in text.lower() for nd in needles)]
    else:
        rows = [(off, text, f"{score * 100:3.0f}%")
                for off, text, score in records(buf, lo)
                if score >= a.min_score and (not needles or any(nd in text.lower() for nd in needles))]

    if a.stats:
        text_bytes = sum(len(t) for _, t, _ in rows)
        print(f"region 0x{lo:06x}..0x{hi:06x}: {len(buf)} bytes, {len(rows)} rows, "
              f"{text_bytes} bytes of literal text shown")

    for off, text, note in rows[:a.limit]:
        print(f"  0x{off:08x}  {note}  {text[:180]}")
    if len(rows) > a.limit:
        print(f"  ... {len(rows) - a.limit} more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
