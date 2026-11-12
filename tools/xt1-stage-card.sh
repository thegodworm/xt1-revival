#!/usr/bin/env bash
# xt1-stage-card.sh — put ONE firmware container on the camera's own SD card, safely.
#
# Why this exists: staging by hand has twice gone wrong in ways that cost a session
# (a hub reader that dropped off the bus, a card left with 59 GiB of test files on it),
# and the wrong block device on this host is a Ventoy install stick that must never be
# written. So identification is by the body's own fingerprint — exFAT, label `disk`,
# 64 GiB class — and everything else is refused.
#
# Default is a dry run. Nothing is written without --write.
#
# Exit codes
#   0  staged, and the bytes were hashed off the medium after a remount
#   2  no card, or more than one plausible card  (nothing written)
#   3  source image is wrong or unreadable
#   4  copy did not survive the remount
#   5  another firmware file is already in the card root
#   6  the candidate device does not look like this body's card
set -euo pipefail

IMAGE="${IMAGE:-reverse-engineering/firmware/controls/5.57-bad-field/FWUP0005.DAT}"
WANT_LABEL="${WANT_LABEL:-disk}"
WANT_BYTES_MIN=$((32 * 1024 * 1024 * 1024))
WANT_BYTES_MAX=$((128 * 1024 * 1024 * 1024))
DEST_NAME="FWUP0005.DAT"
WRITE=0

die() { printf 'xt1-stage-card: %s\n' "$*" >&2; exit "${2:-2}"; }

for arg in "$@"; do
  case "$arg" in
    --write) WRITE=1 ;;
    --list)  LIST_ONLY=1 ;;
    -h|--help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument: $arg (try --help)" 2 ;;
  esac
done
LIST_ONLY="${LIST_ONLY:-0}"

# ---------------------------------------------------------------- candidates
# One line per whole disk, byte-exact size, so the guard is a number not a guess.
candidates=()
printf '%-10s %-14s %-8s %-8s %-6s %s\n' DEVICE SIZE FSTYPE LABEL TRAN "VERDICT"
# Per-device queries rather than one parsed -P line: a parser that silently returns no
# rows is indistinguishable from a host with no card, and that is the failure mode that
# matters here (shipped once in this script's first draft, caught by the test below).
while IFS= read -r name; do
  [ -n "$name" ] || continue
  dev="/dev/$name"
  [ "$(lsblk -dno TYPE "$dev" 2>/dev/null || true)" = "disk" ] || continue
  bytes=$(lsblk -bdno SIZE "$dev" 2>/dev/null || echo 0)
  fstype=$(lsblk -dno FSTYPE "$dev" 2>/dev/null || true)
  label=$(lsblk -dno LABEL "$dev" 2>/dev/null || true)
  tran=$(lsblk -dno TRAN "$dev" 2>/dev/null || true)
  size_h=$(numfmt --to=iec --suffix=B "$bytes" 2>/dev/null || echo "$bytes")
  verdict=""
  # Ventoy puts its labels on PARTITIONS, not on the disk, so a disk-level check misses it
  # entirely — caught by this script's own test against the stick that lives on this host.
  if lsblk -no LABEL "$dev" 2>/dev/null | grep -qxE 'Ventoy|VTOYEFI'; then
    verdict="REFUSE: Ventoy install media"
  elif [ "$bytes" -lt $((8 * 1024 * 1024 * 1024)) ]; then
    verdict="skip: too small to be the card"
  elif [ -z "$fstype" ]; then
    verdict="skip: no filesystem on the device itself"
  elif [ "$fstype" != "exfat" ]; then
    verdict="skip: $fstype, body formats exFAT"
  elif [ "$label" != "$WANT_LABEL" ]; then
    verdict="skip: label '${label}', want '$WANT_LABEL'"
  elif [ "$bytes" -lt "$WANT_BYTES_MIN" ] || [ "$bytes" -gt "$WANT_BYTES_MAX" ]; then
    verdict="skip: $size_h outside the 32-128 GiB class"
  else
    verdict="CANDIDATE"
    candidates+=("$dev")
  fi
  printf '%-10s %-14s %-8s %-8s %-6s %s\n' "$name" "$size_h" "${fstype:--}" "${label:--}" "${tran:--}" "$verdict"
done < <(lsblk -dno NAME 2>/dev/null)

if [ "$LIST_ONLY" = "1" ]; then
  printf '\ncandidate(s): %s\n' "${candidates[*]:-none}"
  exit 0
fi

[ "${#candidates[@]}" -eq 1 ] || die "need exactly one card, found ${#candidates[@]} (see --list)" 2
DEV="${candidates[0]}"

# ---------------------------------------------------------------- source image
[ -r "$IMAGE" ] || die "cannot read image: $IMAGE" 3
SRC_SUM=$(sha256sum "$IMAGE" | cut -d' ' -f1)
SRC_BYTES=$(stat -c '%s' "$IMAGE")
case "$IMAGE" in
  *5.57-bad-field*)
    # The control's whole point is a field that is WRONG on purpose; verify that instead
    # of a manifest, so a modified copy cannot pass as the control.
    field=$(xxd -s 0x20c -l 4 -p "$IMAGE")
    [ "$field" = "217a9a7b" ] || die "5.57 control field is $field, expected 217a9a7b (stock +0x1000)" 3
    printf 'control check : field %s = stock +0x1000, deliberately wrong  [ok]\n' "$field"
    ;;
esac
printf 'image         : %s\nbytes         : %s\nsha256        : %s\n' "$IMAGE" "$SRC_BYTES" "$SRC_SUM"

# ---------------------------------------------------------------- mount
MP=$(lsblk -no MOUNTPOINT "$DEV" 2>/dev/null | head -1 || true)
if [ -z "$MP" ]; then
  MP=$(udisksctl mount -b "$DEV" 2>/dev/null | sed -n 's/^Mounted \(.*\) at \(.*\)$/\2/p')
  MOUNTED_HERE=1
else
  MOUNTED_HERE=0
  printf 'note          : %s already mounted at %s (desktop) — will not unmount it\n' "$DEV" "$MP"
fi
[ -n "${MP:-}" ] && [ -d "$MP" ] || die "could not mount $DEV (try unmounting it in the file manager first)" 2
umount_if_ours() { [ "${MOUNTED_HERE:-0}" = "1" ] && udisksctl unmount -b "$DEV" >/dev/null 2>&1 || true; }
trap umount_if_ours EXIT

# ---------------------------------------------------------------- card state
others=$(find "$MP" -maxdepth 1 -type f \( -iname '*.dat' -o -iname '*.bin' \) ! -name "$DEST_NAME" -printf '%f ' 2>/dev/null || true)
[ -z "$others" ] || die "card root already holds: $others — the updater wants one file only" 5
avail=$(df -B1 --output=avail "$MP" | tail -1)
[ "$avail" -ge $(( SRC_BYTES + 8 * 1024 * 1024 )) ] || die "card has $avail B free, need $(( SRC_BYTES + 8 * 1024 * 1024 ))" 2

if [ "$WRITE" = "0" ]; then
  printf '\nDRY RUN — would copy to %s/%s (%s free). Re-run with --write.\n' "$MP" "$DEST_NAME" "$avail"
  exit 0
fi

# ---------------------------------------------------------------- copy + verify
printf '\ncopying       : %s -> %s/%s\n' "$(basename "$IMAGE")" "$MP" "$DEST_NAME"
cp --no-preserve=mode,ownership,timestamps "$IMAGE" "$MP/$DEST_NAME"
sync
umount_if_ours; MOUNTED_HERE=0

# A fresh mount is what makes the hash a *medium* reading rather than page cache.
MP=$(udisksctl mount -b "$DEV" 2>/dev/null | sed -n 's/^Mounted \(.*\) at \(.*\)$/\2/p') || true
[ -n "${MP:-}" ] && [ -d "$MP" ] || die "remounted device has no mountpoint; verify by hand" 4
MOUNTED_HERE=1
DST_SUM=$(sha256sum "$MP/$DEST_NAME" | cut -d' ' -f1)
DST_BYTES=$(stat -c '%s' "$MP/$DEST_NAME")
umount_if_ours; MOUNTED_HERE=0; MOUNTED_HERE=9   # 9 = already unmounted, trap no-op

printf 'read back     : %s bytes, sha256 %s\n' "$DST_BYTES" "$DST_SUM"
[ "$DST_BYTES" = "$SRC_BYTES" ] && [ "$DST_SUM" = "$SRC_SUM" ] || die "copy did not survive the remount" 4

cat <<EOF

staged and verified off the medium.
  card    : $DEV  ($(lsblk -no SIZE "$DEV" | head -1), label '$WANT_LABEL')
  file    : $DEST_NAME, $DST_BYTES B, sha256 $DST_SUM

before you flash (docs/FIRST-FLASH.md):
  1. cable OUT — the updater wants the body to itself
  2. power on holding DISP/BACK
  3. write down the LITERAL screen wording, a start/finish time, and the power state
     — a run without those three cannot be attributed (F065 §4)
EOF
