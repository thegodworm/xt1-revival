# F001 — Host environment, and getting gphoto2 without root

- **Date:** 2026-11-04
- **Milestone:** 00 — project initialization

## Task

Record the host facts the project depends on, and establish a working `gphoto2` for the
Milestone 01 experiments.

## Results

### Host

| Item | Value |
|---|---|
| OS | Pop!\_OS 24.04 LTS |
| Kernel | 7.2.6-76070206-generic |
| Arch | x86\_64 |
| Python | 3.12.3 |
| git | 2.43.0 |
| User groups | includes `plugdev`, `sudo` |

**Confidence: Confirmed.**

### libgphoto2 was already present; the CLI was not

The runtime library is installed as a system dependency (almost certainly pulled in by
the desktop's camera support):

```
libgphoto2-6t64        2.5.31-2.1ubuntu1.1
libgphoto2-port12t64   2.5.31-2.1ubuntu1.1
libgphoto2-l10n        2.5.31-2.1ubuntu1.1
```

Camlibs are at `/usr/lib/x86_64-linux-gnu/libgphoto2/2.5.31`, port libs at
`libgphoto2_port/0.12.2`. The `gphoto2` command-line tool was **not** installed.

Relevant udev rules are already in place — `60-libgphoto2-6t64.rules` and
`70-camera.rules` — and the user is in `plugdev`. **Inferred:** direct USB access to a
connected camera will not need root. To be confirmed when a camera is actually attached.

### Blocker, and the way around it

`sudo` on this host **requires a password**, which an agent cannot supply:

```
$ sudo -n true
sudo: il est nécessaire de saisir un mot de passe
```

So `apt install gphoto2` is not available to me. Rather than block Phase 1 on a
one-line install, the CLI was staged into a user-local prefix with no root at all:

```bash
cd /tmp/xt1-deb
apt-get download gphoto2 libcdk5t64          # apt-get download needs no privileges
dpkg-deb -x gphoto2_*.deb       ~/.local/xt1-tools
dpkg-deb -x libcdk5t64_*.deb    ~/.local/xt1-tools
```

`libcdk.so.5` was the only unmet dependency. Verified working:

```
gphoto2         2.5.28   gcc, popt(m), exif, cdk, aa, jpeg, readline
libgphoto2      2.5.31   standard camlibs, gcc, no ltdl, EXIF
libgphoto2_port 0.12.2   iolibs: disk ptpip serial usb1 usbdiskdirect usbscsi
```

Note the available iolibs include **`usb1`** (the USB/PTP channel) and **`ptpip`**
(PTP over IP — the transport Fujifilm's Wi-Fi remote uses). Both planned Phase 1
backends have transport support present.

Wrapper: [`tools/xt1-env.sh`](../../tools/xt1-env.sh) — `source` it and use `xt1-gphoto2`.

**Confidence: Confirmed** — version output reproduced above.

### Version caveat, recorded deliberately

The CLI is 2.5.28 (the Ubuntu noble archive build) while the library is 2.5.31. The
soname is unchanged (`libgphoto2.so.6`) so this links and runs, and the *camera support*
— including the X-T1 entry in [F002](F002-libgphoto2-xt1-support.md) — comes from the
**2.5.31 library**, not the CLI. But if an experiment produces a result that looks like a
tooling bug rather than a camera behaviour, this mismatch is the first thing to rule out,
by installing the matching `gphoto2` package properly.

### Still missing

- `tshark` / Wireshark — needed for Experiment 5 (USB capture on write refusal) and
  Experiment 6 (Wi-Fi capture). Not yet staged. USB capture via `usbmon` additionally
  needs a kernel module load and `/dev/usbmon*` access, which **does** require root —
  that step will need a hands-on session, not a workaround.
- Ghidra — Milestone 07 only, not needed in Phase 1.
- `python-gphoto2` bindings — needs `libgphoto2-dev` headers. Deferred to Milestone 02;
  the CLI covers Phase 1, and the bridge can shell out to it in the interim.

## Limitations

The `~/.local/xt1-tools` prefix is a Phase 1 expedient, not a recommendation. If this
project is published, the documented install is `sudo apt install gphoto2 libgphoto2-dev`.
The workaround exists so that an unattended agent session can make progress; it should be
replaced with the real package when convenient.

## Next action

One command, when you have a terminal open, replaces this whole workaround and also
unblocks the packet-capture experiments:

```bash
sudo apt install gphoto2 libgphoto2-dev tshark
```

Not a blocker for Experiments 0–4.
