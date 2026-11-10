#!/usr/bin/env python3
"""
XT1 Revival — search for the algorithm behind the .DAT header checksum.

Scope: READ-ONLY static analysis of the official, publicly distributed firmware update
image. It never touches the camera, writes no image, and cannot repack.

Why this exists
---------------
`fw-unpack.py` reports the stored checksum (`0x7b9a6a21` on X-T1 5.52) as **UNVERIFIED**:
the algorithm published for the HS20 family ("add up all the bytes") does not reproduce it,
and six variants were tried by hand (F008 §4). That single unknown decides whether a
modified firmware image can exist at all, because it is the one field we must set correctly
and cannot.

So this script tries a battery of algorithm/span/endianness combinations and reports any
that reproduce the stored value. A hit is not proof that the camera verifies this field —
only that a candidate exists to test against a repack. A miss is a real result too: it means
repacking is blocked by arithmetic, not by effort, and no amount of menu work changes that.

Usage:
    tools/fw-checksum-probe.py FWUP0005.DAT

Exit:
    0  at least one candidate reproduced the stored checksum
    1  no candidate matched (the gate stands)
    2  the file could not be read or parsed
"""

from __future__ import annotations

import binascii
import struct
import sys
import zlib
from pathlib import Path

XOR_KEY = 0xFF
HDR_SIZE = 0x214
CKSUM_OFF = 0x20C


def spans(blob: bytes) -> dict[str, bytes]:
    """Every plausible region a checksum could cover, each with the field itself neutralised."""
    zeroed = bytearray(blob)
    zeroed[CKSUM_OFF:CKSUM_OFF + 4] = b"\x00\x00\x00\x00"
    payload = blob[HDR_SIZE:]
    return {
        "whole file, checksum field zeroed": bytes(zeroed),
        "whole file, raw": blob,
        "header only, field zeroed": bytes(zeroed[:HDR_SIZE]),
        "header before the field": bytes(zeroed[:CKSUM_OFF]),
        "payload raw (0x214..end)": payload,
        "payload de-obfuscated (XOR FF)": bytes(b ^ XOR_KEY for b in payload),
        "payload from 0 (stored order) XOR FF": bytes(b ^ XOR_KEY for b in blob),
    }


def algorithms(data: bytes) -> dict[str, int]:
    """Candidate digests. Cheap ones first; every one is 32-bit so it can equal the field."""
    out: dict[str, int] = {}

    out["sum of bytes"] = sum(data) & 0xFFFFFFFF

    # Word sums in both byte orders, and the common ones-complement form.
    if len(data) % 4 == 0:
        pairs_le = struct.unpack(f"<{len(data)//4}I", data)
        pairs_be = struct.unpack(f">{len(data)//4}I", data)
        out["sum of u32 LE"] = sum(pairs_le) & 0xFFFFFFFF
        out["sum of u32 BE"] = sum(pairs_be) & 0xFFFFFFFF
        out["ones-complement sum u32 LE"] = (~sum(pairs_le)) & 0xFFFFFFFF
    if len(data) % 2 == 0:
        words_le = struct.unpack(f"<{len(data)//2}H", data)
        out["sum of u16 LE"] = sum(words_le) & 0xFFFFFFFF
        out["ones-complement sum u16 LE"] = (~sum(words_le)) & 0xFFFFFFFF

    out["crc32 (zlib)"] = zlib.crc32(data) & 0xFFFFFFFF
    out["crc32, init 0"] = zlib.crc32(data, 0) & 0xFFFFFFFF
    out["crc32, init 0xFFFFFFFF"] = zlib.crc32(data, 0xFFFFFFFF) & 0xFFFFFFFF
    out["crc32, final not inverted"] = (~zlib.crc32(data)) & 0xFFFFFFFF
    out["adler32"] = zlib.adler32(data) & 0xFFFFFFFF
    out["crc_hqx(0)"] = binascii.crc_hqx(data, 0)
    out["crc_hqx(0xFFFF)"] = binascii.crc_hqx(data, 0xFFFF)
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[0])
        print("usage: tools/fw-checksum-probe.py FWUP0005.DAT", file=sys.stderr)
        return 2

    path = Path(argv[1])
    try:
        blob = path.read_bytes()
    except OSError as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return 2
    if len(blob) < HDR_SIZE:
        print(f"{path} is {len(blob)} bytes, too short to be a .DAT container", file=sys.stderr)
        return 2

    stored, = struct.unpack_from("<I", blob, CKSUM_OFF)
    print(f"file      : {path}  ({len(blob)} bytes)")
    print(f"stored    : 0x{stored:08x}")
    print()

    hits: list[tuple[str, str, int]] = []
    total = 0
    for span_name, data in spans(blob).items():
        for algo_name, value in algorithms(data).items():
            total += 1
            if value == stored:
                hits.append((span_name, algo_name, value))

    print(f"candidates tried : {total}")
    if hits:
        print("\nMATCHES\n")
        for span_name, algo_name, value in hits:
            print(f"  0x{value:08x}  {algo_name}  over  {span_name}")
        print("\n A match is a candidate algorithm, not a verified one: it has to reproduce the")
        print(" stored value on a second image (or on a repack the camera accepts) before any")
        print(" repack can be trusted with the body.")
        return 0

    print("no candidate reproduced the stored value.")
    print()
    print(" That is the gate, stated as arithmetic: we cannot compute the one field a modified")
    print(" image must carry. Until it is found, a repack is a file with a field we are guessing,")
    print(" and the camera on the other end is the only copy of this model we have.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
