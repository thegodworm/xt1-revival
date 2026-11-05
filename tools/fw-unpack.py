#!/usr/bin/env python3
"""
XT1 Revival — unpack a Fujifilm firmware update container (.DAT).

Scope: READ-ONLY static analysis of the *official, publicly distributed* firmware
update image. This tool never touches the camera. It does not repack, and it
deliberately cannot write a .DAT — see docs/findings/F008 and DECISIONS.md D029
for why repacking is gated.

Usage:
    tools/fw-unpack.py <FWUP0005.DAT> [-o OUTDIR]

Container layout (verified against X-T1 5.52, see F008 §3):

    offset  size   field
    0x000   4      hardware/OS version   (u32 LE; 4 on X-T1 5.52)
    0x004   512    model allowlist       (hex-ASCII, 8 hex chars per entry,
                                          NUL/zero padded)
    0x204   4      firmware major        (u32 LE; 5)
    0x208   4      firmware minor        (u32 LE, read as BCD; 0x52 -> "52")
    0x20C   4      checksum              (u32 LE; algorithm UNKNOWN, see below)
    0x210   4      unknown               (u32 LE; 1 on X-T1 5.52)
    0x214   ...    payload, stored bit-inverted (XOR 0xFF)

The published layout comes from Daniel Cook's HS20 EXR research
(https://danielc.dev/blog/hacking-the-fujifilm-digital-cameras/). The field
offsets reproduce exactly on the X-T1 image; the documented checksum algorithm
("add up all the bytes") does NOT. Six variants were tried and none reproduce
the header value — see F008 §4. So this tool reports the stored checksum and
labels it unverified rather than printing a pass/fail it cannot justify.

That distinction matters: a tool that printed "checksum OK" from an algorithm it
guessed would be the same class of error this project has already retracted
three verdicts for (D019, D023, D027) — claiming something the measurement
cannot actually see.
"""

import argparse
import collections
import hashlib
import struct
import sys
from pathlib import Path

HDR_SIZE = 0x214
MODEL_OFF, MODEL_LEN = 0x004, 512
XOR_KEY = 0xFF


def parse_header(blob: bytes) -> dict:
    if len(blob) < HDR_SIZE:
        raise ValueError(f"file is {len(blob)} bytes, too short to be a .DAT container")

    hw_ver, = struct.unpack_from("<I", blob, 0x000)
    major, = struct.unpack_from("<I", blob, 0x204)
    minor, = struct.unpack_from("<I", blob, 0x208)
    checksum, = struct.unpack_from("<I", blob, 0x20C)
    unknown, = struct.unpack_from("<I", blob, 0x210)

    # The minor version is stored so that its *hex* digits read as the decimal
    # minor: 0x52 -> "52" -> 5.52. Formatting as decimal (82) would silently
    # mislabel the image, so format as hex.
    version = f"{major}.{minor:02x}"

    return {
        "hw_os_version": hw_ver,
        "major": major,
        "minor_raw": minor,
        "version": version,
        "checksum_stored": checksum,
        "unknown_0x210": unknown,
        "models": decode_models(blob[MODEL_OFF:MODEL_OFF + MODEL_LEN]),
        "payload_offset": HDR_SIZE,
        "payload_size": len(blob) - HDR_SIZE,
    }


def decode_models(field: bytes) -> list:
    """The model field is hex-ASCII: each byte is an ASCII hex digit, and the
    decoded bytes are themselves ASCII digits forming 8-character hardware IDs.

    Returns the list of non-zero IDs. Trailing all-zero entries are padding.
    """
    try:
        decoded = bytes.fromhex(field.decode("ascii")).decode("ascii")
    except (UnicodeDecodeError, ValueError) as exc:
        return [f"<undecodable: {exc}>"]

    ids = [decoded[i:i + 8] for i in range(0, len(decoded), 8)]
    return [i for i in ids if i and set(i) != {"0"}]


def deobfuscate(payload: bytes) -> bytes:
    return bytes(b ^ XOR_KEY for b in payload)


def entropy_report(payload: bytes) -> list:
    hist = collections.Counter(payload)
    total = len(payload)
    return [(b, c, 100.0 * c / total) for b, c in hist.most_common(5)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dat", type=Path, help="official firmware .DAT image")
    ap.add_argument("-o", "--outdir", type=Path, default=None,
                    help="write de-obfuscated payload here (default: alongside input)")
    args = ap.parse_args()

    if not args.dat.is_file():
        print(f"fw-unpack: no such file: {args.dat}", file=sys.stderr)
        return 1

    blob = args.dat.read_bytes()
    try:
        hdr = parse_header(blob)
    except ValueError as exc:
        print(f"fw-unpack: {exc}", file=sys.stderr)
        return 1

    print(f"file            : {args.dat.name}")
    print(f"size            : {len(blob)} bytes ({len(blob) / 2**20:.1f} MiB)")
    print(f"sha256          : {hashlib.sha256(blob).hexdigest()}")
    print(f"md5             : {hashlib.md5(blob).hexdigest()}")
    print()
    print(f"hw/os version   : {hdr['hw_os_version']}")
    print(f"firmware version: {hdr['version']}  "
          f"(major={hdr['major']}, minor=0x{hdr['minor_raw']:02x} read as BCD)")
    print(f"checksum stored : 0x{hdr['checksum_stored']:08x}  "
          f"[UNVERIFIED — algorithm unknown, see F008 §4]")
    print(f"unknown @0x210  : {hdr['unknown_0x210']}")
    print(f"model allowlist : {len(hdr['models'])} hardware ID(s)")
    for mid in hdr["models"]:
        print(f"                  {mid}")
    print()
    print(f"payload offset  : 0x{hdr['payload_offset']:x}")
    print(f"payload size    : {hdr['payload_size']} bytes "
          f"({hdr['payload_size'] / 2**20:.1f} MiB)")

    payload = blob[hdr["payload_offset"]:]
    print("payload bytes   : " + ", ".join(
        f"0x{b:02x}={pct:.1f}%" for b, _, pct in entropy_report(payload)))

    plain = deobfuscate(payload)
    outdir = args.outdir or args.dat.parent
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / (args.dat.stem + "-payload-xor.bin")
    out.write_bytes(plain)
    print()
    print(f"wrote           : {out}")
    print(f"payload sha256  : {hashlib.sha256(plain).hexdigest()}")
    print()
    print("NOTE: this is the vendor's UPDATE image, not a dump of your camera's")
    print("      ROM. It is not a restore image for a bricked body. See F008 §2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
