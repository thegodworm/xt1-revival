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
    tools/fw-checksum-probe.py --deep FWUP0005.DAT

--deep adds the families the default sweep leaves out: non-reflected CRC-32 (the BZIP2,
MPEG-2 and POSIX/cksum constructions), truncated MD5 / SHA-1 / SHA-256 / SHA-512 / BLAKE2b,
and comparisons against the byte-swapped field. The MSB-first CRC is computed through a bit
reflection shortcut for speed, but that shortcut is *calibrated* against a table-driven
reference and against the published BZIP2 / MPEG-2 / POSIX check values before any result
is reported. If that self-test fails the tool exits 3 rather than reporting a miss it cannot
vouch for.

Exit:
    0  at least one candidate reproduced the stored checksum
    1  no candidate matched (the gate stands)
    2  the file could not be read or parsed
    3  the tool's own self-test failed — no result is trustworthy, none is reported
"""

from __future__ import annotations

import binascii
import hashlib
import os
import struct
import sys
import zlib
from pathlib import Path

XOR_KEY = 0xFF
HDR_SIZE = 0x214
CKSUM_OFF = 0x20C

CHECK = b"123456789"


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


# --------------------------------------------------------------------------- deep families


def _rev_bits_table() -> bytes:
    return bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


REV_BITS = _rev_bits_table()


def _bitrev32(value: int) -> int:
    return int(f"{value & 0xFFFFFFFF:032b}"[::-1], 2)


def _table_msb(poly: int) -> tuple[int, ...]:
    table = []
    for byte in range(256):
        crc = byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFFFFFFFF if crc & 0x80000000 else (crc << 1) & 0xFFFFFFFF
        table.append(crc)
    return tuple(table)


_TBL_MSB = _table_msb(0x04C11DB7)


def crc32_msb_slow(data: bytes, init: int) -> int:
    """MSB-first CRC-32, no final xor. Table-driven reference; too slow for the whole image."""
    crc = init & 0xFFFFFFFF
    table = _TBL_MSB
    for byte in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ table[((crc >> 24) ^ byte) & 0xFF]
    return crc


def _crc32_refl_raw(data: bytes, init: int) -> int:
    """Reflected CRC-32 register initialised to `init`, without the final inversion."""
    return zlib.crc32(data, init ^ 0xFFFFFFFF) ^ 0xFFFFFFFF


def _candidate_msb(data: bytes, init: int, data_mode: str, init_mode: str, out_mode: str) -> int:
    """One guess at the reflection mapping, parameterised so it can be calibrated rather than assumed."""
    if data_mode == "plain":
        stream = data
    elif data_mode == "bits":
        stream = data.translate(REV_BITS)
    else:  # bits and byte order both reversed — the mapping this tool first assumed, and got wrong
        stream = data[::-1].translate(REV_BITS)
    seed = init if init_mode == "plain" else _bitrev32(init)
    raw = _crc32_refl_raw(stream, seed)
    return raw if out_mode == "plain" else _bitrev32(raw)


def _calibrate() -> tuple[str, str, str] | None:
    """Find the data/init/output transforms that reproduce the table-driven MSB reference.

    Selection is by *ground truth*, not by self-consistency: the transformation is the one
    that reproduces the published CRC-32/BZIP2 and MPEG-2 check values for "123456789", and
    then agrees with the slow reference on random bytes. Two earlier versions of this function
    were wrong in instructive ways — the first reversed byte order as well as bit order, and
    the second calibrated against a page-periodic sample, on which several transforms are
    indistinguishable. A check value cannot be fooled by either mistake.
    """
    sample = os.urandom(4096)
    for data_mode in ("plain", "bits", "bits+reverse"):
        for init_mode in ("plain", "bits"):
            for out_mode in ("plain", "bits"):
                def guess(init: int) -> int:
                    return _candidate_msb(CHECK, init, data_mode, init_mode, out_mode)

                if (guess(0xFFFFFFFF) ^ 0xFFFFFFFF) != 0xFC891918:  # CRC-32/BZIP2
                    continue
                if guess(0xFFFFFFFF) != 0x0376E6E7:  # CRC-32/MPEG-2
                    continue
                if not all(
                    _candidate_msb(sample, init, data_mode, init_mode, out_mode)
                    == crc32_msb_slow(sample, init)
                    for init in (0x00000000, 0xFFFFFFFF, 0x12345678)
                ):
                    continue
                return (data_mode, init_mode, out_mode)
    return None


_MSB_MODE = _calibrate()


def crc32_msb_fast(data: bytes, init: int) -> int:
    """MSB-first CRC-32 via the calibrated reflection mapping (see `_calibrate`)."""
    if _MSB_MODE is None:
        raise RuntimeError("MSB-first CRC calibration failed; big-endian CRC families are untested")
    return _candidate_msb(data, init, *_MSB_MODE)


def cksum_posix(data: bytes) -> int:
    """POSIX `cksum`: MSB-first CRC-32, init 0, byte count appended little-endian, result inverted."""
    length = len(data)
    extra = length.to_bytes(max(1, (length.bit_length() + 7) // 8), "little")
    return crc32_msb_fast(data + extra, 0) ^ 0xFFFFFFFF


def self_test() -> list[str]:
    """Validate every shortcut against published check values before trusting any result."""
    if _MSB_MODE is None:
        return [
            "no reflection mapping reproduced the table-driven MSB CRC: the big-endian CRC "
            "families cannot be tested, and a miss would be a lie"
        ]
    problems: list[str] = []
    expected = {
        ("msb", 0xFFFFFFFF, 0xFFFFFFFF): 0xFC891918,  # CRC-32/BZIP2
        ("msb", 0xFFFFFFFF, 0x00000000): 0x0376E6E7,  # CRC-32/MPEG-2
        ("refl", 0xFFFFFFFF, 0xFFFFFFFF): 0xCBF43926,  # CRC-32/ISO-HDLC
        ("refl", 0xFFFFFFFF, 0x00000000): 0x340BC6D9,  # CRC-32/JAMCRC
        ("refl", 0x00000000, 0xFFFFFFFF): 0xD202D277,  # crc32 with init 0
        ("msb", 0x00000000, 0xFFFFFFFF): 0x765E7680,  # CRC-32/POSIX, no length appended
    }
    for (kind, init, xorout), want in expected.items():
        got = (
            crc32_msb_fast(CHECK, init) ^ xorout
            if kind == "msb"
            else _crc32_refl_raw(CHECK, init) ^ xorout
        )
        if got != want:
            problems.append(f"{kind} init=0x{init:08x} xorout=0x{xorout:08x}: got 0x{got:08x}, want 0x{want:08x}")

    if crc32_msb_slow(CHECK, 0xFFFFFFFF) ^ 0xFFFFFFFF != 0xFC891918:
        problems.append("table-driven MSB reference does not reproduce CRC-32/BZIP2")
    # cksum(1) appends the byte count, so it is *not* CRC-32/POSIX's check value: `cksum` of
    # "123456789" is 930766865 (`930766865 9`), while the catalogue's length-free POSIX check
    # is 0x765E7680. Both are asserted, because conflating them is how this test lied twice.
    if cksum_posix(CHECK) != 930766865:
        problems.append(f"cksum does not reproduce its check value: {cksum_posix(CHECK)} != 930766865")

    sample = os.urandom(4096)
    for init in (0x00000000, 0xFFFFFFFF, 0x12345678):
        if crc32_msb_fast(sample, init) != crc32_msb_slow(sample, init):
            problems.append(f"fast and reference MSB CRC disagree at init 0x{init:08x}")
    return problems


def deep_algorithms(data: bytes) -> dict[str, int]:
    """The families the default sweep leaves out. Slower, but still all 32-bit."""
    out: dict[str, int] = {}

    for init in (0x00000000, 0xFFFFFFFF):
        for xorout in (0x00000000, 0xFFFFFFFF):
            out[f"CRC-32 MSB init 0x{init:08x} xorout 0x{xorout:08x}"] = (
                crc32_msb_fast(data, init) ^ xorout
            )
            out[f"CRC-32 refl init 0x{init:08x} xorout 0x{xorout:08x}"] = (
                _crc32_refl_raw(data, init) ^ xorout
            )

    out["cksum/POSIX (byte count appended)"] = cksum_posix(data)

    for name, digest in (
        ("MD5", hashlib.md5(data).digest()),
        ("SHA-1", hashlib.sha1(data).digest()),
        ("SHA-256", hashlib.sha256(data).digest()),
        ("SHA-512", hashlib.sha512(data).digest()),
        ("BLAKE2b-8", hashlib.blake2b(data, digest_size=8).digest()),
    ):
        out[f"{name} first 4 LE"] = int.from_bytes(digest[:4], "little")
        out[f"{name} first 4 BE"] = int.from_bytes(digest[:4], "big")
        out[f"{name} last 4 LE"] = int.from_bytes(digest[-4:], "little")
        out[f"{name} last 4 BE"] = int.from_bytes(digest[-4:], "big")
    return out


def main(argv: list[str]) -> int:
    deep = "--deep" in argv
    args = [a for a in argv[1:] if a != "--deep"]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[0])
        print("usage: tools/fw-checksum-probe.py [--deep] FWUP0005.DAT", file=sys.stderr)
        return 2

    if deep:
        problems = self_test()
        if problems:
            print("self-test FAILED — refusing to report a result:", file=sys.stderr)
            for line in problems:
                print(f"  {line}", file=sys.stderr)
            return 3

    path = Path(args[0])
    try:
        blob = path.read_bytes()
    except OSError as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return 2
    if len(blob) < HDR_SIZE:
        print(f"{path} is {len(blob)} bytes, too short to be a .DAT container", file=sys.stderr)
        return 2

    stored, = struct.unpack_from("<I", blob, CKSUM_OFF)
    swapped = int.from_bytes(stored.to_bytes(4, "little"), "big")
    print(f"file      : {path}  ({len(blob)} bytes)")
    print(f"stored    : 0x{stored:08x}   (byte-swapped: 0x{swapped:08x})")
    print(f"mode      : {'deep' if deep else 'default'}")
    print()

    hits: list[tuple[str, str, int]] = []
    total = 0
    per_span: dict[str, int] = {}
    for span_name, data in spans(blob).items():
        candidates = algorithms(data)
        if deep:
            candidates.update(deep_algorithms(data))
        per_span[span_name] = len(candidates)
        for algo_name, value in candidates.items():
            total += 1
            if value in (stored, swapped):
                hits.append((span_name, algo_name, value))

    for span_name, count in per_span.items():
        print(f"  {count:4d} candidates over  {span_name}")
    print(f"\ncandidates tried : {total}")
    print("by chance a single candidate matches with probability 2^-32, so a hit here is")
    print("unlikely to be coincidence; it still needs a second image to be a confirmation.")

    if hits:
        print("\nMATCHES\n")
        for span_name, algo_name, value in hits:
            note = "  (byte-swapped field)" if value == swapped and value != stored else ""
            print(f"  0x{value:08x}  {algo_name}  over  {span_name}{note}")
        print("\n A match is a candidate algorithm, not a verified one: it has to reproduce the")
        print(" stored value on a second image (or on a repack the camera accepts) before any")
        print(" repack can be trusted with the body.")
        return 0

    print("\nno candidate reproduced the stored value.")
    print()
    print(" That is the gate, stated as arithmetic: we cannot compute the one field a modified")
    print(" image must carry. Until it is found, a repack is a file with a field we are guessing,")
    print(" and the camera on the other end is the only copy of this model we have.")
    print()
    print(" What a miss does and does not say: it disproves these families over these spans.")
    print(" It says nothing about constructions that are keyed, that cover data we cannot see")
    print(" (an intermediate compression stage), or that are not checksums at all.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
