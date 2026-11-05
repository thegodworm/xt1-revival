#!/usr/bin/env python3
"""
fw-table-walk.py — bound a fixed-stride name table in a firmware payload.

WHY THIS EXISTS
---------------
F008 characterised two firmware tables from their *neighbours* — six adjacent names
that looked thematically right. One of those claims (ISODIAL in a "settings table")
was wrong, and F010 retracted it: the table was the UI display-state enum, 232 slots
wide, and the six-name sample had been unrepresentative of it.

D033 is the rule that came out of that: no claim about what a firmware table *is*
without recording its stride and its bounds. This script is that rule in executable
form, so bounding a table costs a command rather than ten minutes of hexdump reading.

It does NOT interpret. It measures: stride, extent, membership, sentinels. Deciding
what a table means from its membership is a separate, human step.

READ-ONLY. Opens the payload 'rb' and never writes to it.

USAGE
    fw-table-walk.py PAYLOAD ANCHOR [--stride N] [--tsv OUT.tsv]

    ANCHOR is a name present in the table ("ISOMENU") or a payload offset ("0x82dab0").
    --stride is inferred from the anchor's neighbours when omitted.

EXIT
    0  table bounded
    2  anchor not found / not unique, or no consistent stride — nothing is claimed
"""

import argparse
import re
import sys

# A name slot: an uppercase-ish identifier, NUL-terminated, NUL-padded to the stride.
# Digits and '_' are in because the real tables contain 3D2RECSEQUENCE and
# AUSG_REC_*_EVF_H. Anchored at the start only — the trailer is handled separately.
NAME_RE = re.compile(rb"^[A-Z0-9][A-Z0-9_]*")

# F010 found exactly three slots in the UI-state enum carrying a stray 0x09 byte.
# It sits INSIDE the name field, between the last letter and the NUL — i.e. the stored
# string is literally "ISOAUTOSET\t". So the trailer has to be stripped off the name
# before matching, not looked for in the padding after the NUL. Getting that backwards
# made the walk reject those three slots and stop dead at each of them, under-reporting
# a 232-slot table as 131 — the same truncation F010's first attempt hit, reintroduced.
# Trailer bytes are recorded, never silently dropped.
MAX_TRAILER = 4


def slot_name(buf, off, stride):
    """Return (name, trailer_hex) if buf[off:off+stride] is a plausible name slot, else None."""
    raw = buf[off : off + stride]
    if len(raw) < stride:
        return None
    nul = raw.find(b"\x00")
    if nul <= 0:  # empty slot, or no terminator inside the stride
        return None
    field = raw[:nul]
    m = NAME_RE.match(field)
    if not m:
        return None
    name = m.group(0)
    trailer = field[len(name) :]
    if len(trailer) > MAX_TRAILER:
        return None
    # Padding after the NUL must be all NUL, or this is not a padded fixed-stride slot.
    if raw[nul:].strip(b"\x00"):
        return None
    return name.decode("ascii"), trailer.hex()


def infer_stride(buf, anchor):
    """Measure the gap to the next name-looking run after the anchor, both directions."""
    # Candidate strides: distance from anchor to the next printable-run start.
    gaps = []
    for direction in (1, -1):
        off = anchor + direction
        # Walk until we find the start of another A-Z run preceded by NUL.
        for _ in range(256):
            if off < 1 or off + 2 >= len(buf):
                break
            if buf[off - 1] == 0 and 0x41 <= buf[off] <= 0x5A and buf[off + 1] != 0:
                gaps.append(abs(off - anchor))
                break
            off += direction
    if not gaps:
        return None
    # The stride is the common gap; require both directions to agree so a single
    # coincidental neighbour cannot set it.
    if len(gaps) == 2 and gaps[0] == gaps[1]:
        return gaps[0]
    return None


def walk(buf, anchor, stride):
    """Walk outward from anchor in stride steps while slots remain valid name slots."""
    first = anchor
    while True:
        prev = first - stride
        if prev < 0 or slot_name(buf, prev, stride) is None:
            break
        first = prev
    last = anchor
    while True:
        nxt = last + stride
        if nxt + stride > len(buf) or slot_name(buf, nxt, stride) is None:
            break
        last = nxt
    return first, last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("payload")
    ap.add_argument("anchor", help="a name in the table, or a 0x-prefixed payload offset")
    ap.add_argument("--stride", type=lambda s: int(s, 0), default=None)
    ap.add_argument("--tsv", default=None)
    args = ap.parse_args()

    with open(args.payload, "rb") as fh:
        buf = fh.read()

    if args.anchor.lower().startswith("0x"):
        anchor = int(args.anchor, 16)
        if anchor >= len(buf):
            print(f"anchor {args.anchor} is past end of payload", file=sys.stderr)
            return 2
    else:
        hits = [m.start() for m in re.finditer(re.escape(args.anchor.encode()), buf)]
        if len(hits) != 1:
            # Ambiguity is a stop, not something to resolve by picking one. A name that
            # appears twice may be in two different tables.
            print(
                f"anchor {args.anchor!r}: {len(hits)} occurrences, need exactly 1"
                + (f" — {[hex(h) for h in hits]}" if hits else ""),
                file=sys.stderr,
            )
            return 2
        anchor = hits[0]

    stride = args.stride or infer_stride(buf, anchor)
    if stride is None:
        print(
            "could not infer a stride that both neighbours agree on — "
            "pass --stride explicitly, and say in the write-up that it was asserted",
            file=sys.stderr,
        )
        return 2

    if slot_name(buf, anchor, stride) is None:
        print(f"offset {anchor:#x} is not a valid name slot at stride {stride}", file=sys.stderr)
        return 2

    first, last = walk(buf, anchor, stride)
    count = (last - first) // stride + 1

    rows = []
    for i in range(count):
        off = first + i * stride
        name, trailer = slot_name(buf, off, stride)
        rows.append((i, off, name, trailer))

    anchor_idx = (anchor - first) // stride
    print(f"payload      : {args.payload}")
    print(f"anchor       : {rows[anchor_idx][2]} @ {anchor:#x} (index {anchor_idx})")
    print(f"stride       : {stride} (0x{stride:x}) bytes" + ("" if args.stride else " [inferred]"))
    print(f"bounds       : {first:#x} .. {last:#x}  ({count} slots)")
    print(f"first / last : {rows[0][2]} / {rows[-1][2]}")
    trailers = [r for r in rows if r[3]]
    print(f"trailers     : {len(trailers)} slot(s) with a non-NUL trailer")
    for i, off, name, t in trailers:
        print(f"               [{i}] {name} @ {off:#x} trailer={t}")
    # A sentinel is evidence the table is complete rather than clipped by the predicate.
    sentinels = [r for r in rows if r[2] in ("MAX", "LAST", "END", "NUM", "COUNT")]
    if sentinels:
        print("sentinels    : " + ", ".join(f"{r[2]}({r[0]})" for r in sentinels))
    else:
        print("sentinels    : none — extent is bounded by the predicate, not by the data")

    if args.tsv:
        with open(args.tsv, "w") as fh:
            fh.write(f"# source: {args.payload}\n")
            fh.write(f"# anchor: {rows[anchor_idx][2]} @ {anchor:#x}\n")
            fh.write(f"# stride: {stride} bytes\n")
            fh.write(f"# bounds: {first:#x}..{last:#x} ({count} slots)\n")
            fh.write(f"# extracted by tools/fw-table-walk.py (D033)\n")
            fh.write("index\toffset\tname\ttrailer\n")
            for i, off, name, t in rows:
                fh.write(f"{i}\t{off:#x}\t{name}\t{t}\n")
        print(f"tsv          : {args.tsv}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
