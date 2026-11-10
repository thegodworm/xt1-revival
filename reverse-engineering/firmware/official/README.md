# Official X-T1 firmware update image

**This is the vendor's UPDATE image. It is not a dump of our camera's ROM, and it is
not a restore image for a bricked body.** See
[F008 §2](../../../docs/findings/F008-firmware-image-and-the-dump-circularity.md) and
[D028](../../../DECISIONS.md) for why that distinction is load-bearing and why a true
pre-risk backup of this body is not currently obtainable.

The binaries are **not committed** — 40.6 MiB each, and the vendor file is redistributable
only from Fujifilm. Hashes are in `MANIFEST.sha256`; re-acquire and re-derive as below.

## Re-acquire

```sh
curl -L -o FWUP0005.DAT \
  'https://dl.fujifilm-x.com/support/firmware/x-t1-552-9cy17ibx/FWUP0005.DAT'
sha256sum -c MANIFEST.sha256   # FWUP0005.DAT line must pass
```

Landing page (version/date/changelog):
<https://fujifilm-x.com/global/support/download/firmware/cameras/x-t1/>

| | |
|---|---|
| Version | 5.52 — matches what the body reports over PTP ([F004](../../../docs/findings/F004-usb-enumeration-mtp-mode.md)) |
| Released | 2020-09-17 |
| Size | 42 599 472 bytes |
| sha256 | `4cf56ba6abb4298a844422c016289228bb0acce0a2ae2c6755c05fffb38e92db` |

## Derive the de-obfuscated payload

```sh
../../../tools/fw-unpack.py FWUP0005.DAT
sha256sum -c MANIFEST.sha256   # both lines must now pass
```

`fw-unpack.py` parses the container, prints the header fields, and writes
`FWUP0005-payload-xor.bin` (payload XOR `0xFF`). It is read-only by design and cannot
write a `.DAT` — repacking is gated by [D029](../../../DECISIONS.md).

The stored checksum `0x7b9a6a21` is reported **UNVERIFIED**: the published algorithm does
not reproduce it and six variants were tried. See F008 §4.

A tool now searches for it: `tools/fw-checksum-probe.py --deep` tried **294** combinations of
algorithm, region and byte order on 2026-11-10 and matched nothing — including the big-endian
CRC-32 constructions (BZIP2, MPEG-2, POSIX `cksum`) and truncated MD5/SHA-1/SHA-256/SHA-512/
BLAKE2b. That is the gate on repacking, stated as arithmetic.

## Do not flash anything from here

[D029](../../../DECISIONS.md) forbids it. An X-T1 on this exact firmware version has been
bricked by a custom build with **no confirmed recovery**
(<https://github.com/justjake/fujimod/issues/12>).
