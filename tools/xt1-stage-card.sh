#!/usr/bin/env bash
# xt1-stage-card.sh — put ONE firmware container on the camera's own SD card, safely.
#
# Why this exists: staging by hand has twice gone wrong in ways that cost a session
# (a hub reader that dropped off the bus, a card left with 59 GiB of test files on it),
# and the wrong block device on this host is a Ventoy install stick that must never be
# written. So identification is by the body's own fingerprint — exFAT, label `disk`,
# 64 GiB class — and everything else is refused. The fingerprint is resolved to the device
# that carries the filesystem: the real card is partitioned (sdc -> sdc1), so a disk-level
# check alone rejected it.
#
# Modes
#   --list                 identify only, write nothing
#   --simulate [DIR]       run the real copy/verify code against DIR (a plain directory),
#                          so the copy path is exercised on a desk with no card present.
#                          Mounting a loopback image needs root, which this project forbids;
#                          this shares the copy function instead of imitating it.
#   --write                the real thing: mount, copy, sync, remount, hash off the medium
#   --unlabelled           the card carries no exFAT volume label (verified on this host:
#                          the root directory holds no 0x83 entry, 2026-11-15). Accept it by
#                          size and filesystem instead of the 'disk' label. Ventoy, non-exFAT,
#                          wrong size and ambiguity are still refused — this is not a bypass.
#   (default)              dry run: identify, then say what it would do
#
# Exit codes
#   0  staged and hashed off the medium (or simulated successfully)
#   2  no card, more than one plausible card, or not enough space   (nothing written)
#   3  source image wrong or unreadable; 5.57 control field no longer deliberately wrong
#   4  copy did not survive the remount / read-back
#   5  another firmware file is already in the card root
set -euo pipefail

IMAGE="${IMAGE:-reverse-engineering/firmware/controls/5.57-bad-field/FWUP0005.DAT}"
WANT_LABEL="${WANT_LABEL:-disk}"
WANT_BYTES_MIN=$((32 * 1024 * 1024 * 1024))
WANT_BYTES_MAX=$((128 * 1024 * 1024 * 1024))
DEST_NAME="FWUP0005.DAT"
WRITE=0
LIST_ONLY=0
UNLABELLED=0
SIMULATE=""

die() { printf 'xt1-stage-card: %s\n' "$*" >&2; exit "${2:-2}"; }

want_arg=
for arg in "$@"; do
  if [ -n "$want_arg" ]; then SIMULATE="$arg"; want_arg=; continue; fi
  case "$arg" in
    --write)    WRITE=1 ;;
    --list)     LIST_ONLY=1 ;;
    --unlabelled) UNLABELLED=1 ;;
    --simulate) SIMULATE="__auto__"; want_arg=1 ;;
    -h|--help)  sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)          die "unknown argument: $arg (try --help)" 2 ;;
  esac
done

# ---------------------------------------------------------------- candidates
candidates=()
candidate_disks=()
candidate_labels=()
identify() {
  printf '%-10s %-14s %-8s %-8s %-6s %s\n' DEVICE SIZE FSTYPE LABEL TRAN "VERDICT"
  local name dev bytes fstype label tran size_h verdict
  while IFS= read -r name; do
    [ -n "$name" ] || continue
    dev="/dev/$name"
    [ "$(lsblk -dno TYPE "$dev" 2>/dev/null || true)" = "disk" ] || continue
    bytes=$(lsblk -bdno SIZE "$dev" 2>/dev/null || echo 0)
    fstype=$(lsblk -dno FSTYPE "$dev" 2>/dev/null || true)
    label=$(lsblk -dno LABEL "$dev" 2>/dev/null || true)
    tran=$(lsblk -dno TRAN "$dev" 2>/dev/null || true)
    # The body formats its card as ONE exFAT filesystem, but that filesystem can live on a
    # partition — the real card on this host is sdc -> sdc1 — and fingerprinting only the
    # disk rejected it while every other check passed. Resolve to the device that actually
    # carries the filesystem and keep the disk for the size class. More than one candidate
    # partition stays a refusal: picking the first would be a guess about the owner's card.
    fsdev="$dev"
    mapfile -t parts < <(lsblk -lno NAME,FSTYPE "$dev" 2>/dev/null \
                           | awk -v self="$name" '$1 != self && $2 != "" { print $1 }')
    if [ "${#parts[@]}" -eq 1 ]; then fsdev="/dev/${parts[0]}"; fi
    if [ "$fsdev" != "$dev" ] || [ -z "$fstype" ] || [ -z "$label" ]; then
      fstype=$(lsblk -dno FSTYPE "$fsdev" 2>/dev/null || true)
      label=$(lsblk -dno LABEL "$fsdev" 2>/dev/null || true)
      # lsblk takes LABEL from the udev database, which the reader's node does not always get
      # populated; blkid reads the superblock. Either source is fine, an empty label is not.
      [ -n "$label" ] || label=$(blkid -o value -s LABEL "$fsdev" 2>/dev/null || true)
    fi
    size_h=$(numfmt --to=iec --suffix=B "$bytes" 2>/dev/null || echo "$bytes")
    verdict=""
    # Ventoy puts its labels on PARTITIONS, not on the disk, so a disk-level check misses
    # it entirely — caught by this script's own test against the stick on this host.
    if lsblk -no LABEL "$dev" 2>/dev/null | grep -qxE 'Ventoy|VTOYEFI'; then
      verdict="REFUSE: Ventoy install media"
    elif [ "$bytes" -lt $((8 * 1024 * 1024 * 1024)) ]; then
      verdict="skip: too small to be the card"
    elif [ -z "$fstype" ]; then
      verdict="skip: no filesystem on the disk or its single partition"
    elif [ "$fstype" != "exfat" ]; then
      verdict="skip: $fstype, body formats exFAT"
    elif [ -n "$label" ] && [ "$label" != "$WANT_LABEL" ]; then
      verdict="skip: label '$label', want '$WANT_LABEL'"
    elif [ -z "$label" ] && [ "$UNLABELLED" != "1" ]; then
      verdict="skip: no exFAT volume label (use --unlabelled if this is the card)"
    fi
    if [ -z "$verdict" ]; then
      if [ "$bytes" -lt "$WANT_BYTES_MIN" ] || [ "$bytes" -gt "$WANT_BYTES_MAX" ]; then
        verdict="skip: $size_h outside the 32-128 GiB class"
      else
        verdict="CANDIDATE"
        [ "$fsdev" = "$dev" ] || verdict="CANDIDATE (fs ${fsdev##*/})"
        [ -n "$label" ] || verdict="$verdict, unlabelled"
        candidates+=("$fsdev")
        candidate_disks+=("$dev")
        candidate_labels+=("${label:-none}")
      fi
    fi
    printf '%-10s %-14s %-8s %-8s %-6s %s\n' "$name" "$size_h" "${fstype:--}" "${label:--}" "${tran:--}" "$verdict"
  done < <(lsblk -dno NAME 2>/dev/null)
}

# ---------------------------------------------------------------- source image
check_image() {
  [ -r "$IMAGE" ] || die "cannot read image: $IMAGE" 3
  SRC_SUM=$(sha256sum "$IMAGE" | cut -d' ' -f1)
  SRC_BYTES=$(stat -c '%s' "$IMAGE")
  # The 5.57 control's whole point is a field that is WRONG on purpose, so verify it rather
  # than trusting a manifest. Keyed on CONTENT (version 0x57), not on the path: the first
  # version of this check matched the filename, and the test below — which patches the field
  # back to stock under a different name — walked straight past it.
  local v2 field
  # `od`, not `xxd`: xxd is absent on this host (verified 2026-11-15), and its absence made the
  # control check silently compare against empty strings — which would have *passed* any image.
  v2=$(od -An -tx1 -j $((0x208)) -N 4 "$IMAGE" | tr -d ' \n')
  field=$(od -An -tx1 -j $((0x20c)) -N 4 "$IMAGE" | tr -d ' \n')
  if [ "$v2" = "57000000" ]; then
    [ "$field" = "217a9a7b" ] || die "5.57 image carries field $field, expected 217a9a7b (stock +0x1000) — is this still the control?" 3
    printf 'control check : version 0x57, field %s = stock +0x1000, deliberately wrong  [ok]\n' "$field"
  fi
  printf 'image         : %s\nbytes         : %s\nsha256        : %s\n' "$IMAGE" "$SRC_BYTES" "$SRC_SUM"
}

# ---------------------------------------------------------------- the copy itself
# One implementation, used by --write and --simulate alike: a simulation that re-implements
# the copy proves nothing about the code that will run on the day.
stage_into() {
  local root=$1 img=$2 others avail
  others=$(find "$root" -maxdepth 1 -type f \( -iname '*.dat' -o -iname '*.bin' \) \
             ! -name "$DEST_NAME" -printf '%f ' 2>/dev/null || true)
  if [ -n "$others" ]; then
    printf 'xt1-stage-card: card root already holds: %s — the updater wants one file only\n' "$others" >&2
    return 5
  fi
  avail=$(df -B1 --output=avail "$root" | tail -1)
  if [ "$avail" -lt $(( SRC_BYTES + 8 * 1024 * 1024 )) ]; then
    printf 'xt1-stage-card: %s has %s B free, need %s\n' "$root" "$avail" \
      "$(( SRC_BYTES + 8 * 1024 * 1024 ))" >&2
    return 2
  fi
  cp --no-preserve=mode,ownership,timestamps "$img" "$root/$DEST_NAME"
  sync
  printf 'copied        : %s/%s\n' "$root" "$DEST_NAME"
}

hash_dest() { sha256sum "$1/$DEST_NAME" | cut -d' ' -f1; }

# ---------------------------------------------------------------- simulate
if [ -n "$SIMULATE" ]; then
  check_image
  if [ "$SIMULATE" = "__auto__" ]; then
    SIMULATE=$(mktemp -d "${TMPDIR:-/tmp}/xt1-card-sim.XXXXXX")
    AUTO_DIR=1
  else
    mkdir -p "$SIMULATE"; AUTO_DIR=0
  fi
  printf '\nSIMULATION — a plain directory standing in for the card root. No block device,\n'
  printf 'no mount, nothing removable is touched.\n\n'
  stage_into "$SIMULATE" "$IMAGE"; rc=$?
  [ "$rc" -eq 0 ] || exit "$rc"
  GOT=$(hash_dest "$SIMULATE")
  GOT_BYTES=$(stat -c '%s' "$SIMULATE/$DEST_NAME")
  printf 'read back     : %s bytes, sha256 %s\n' "$GOT_BYTES" "$GOT"
  if [ "$GOT_BYTES" = "$SRC_BYTES" ] && [ "$GOT" = "$SRC_SUM" ]; then
    printf 'verify        : identical to source  [ok]\n'
    [ "${AUTO_DIR:-0}" = "1" ] && rm -rf "$SIMULATE"
    exit 0
  fi
  die "simulated copy mismatch (bytes $GOT_BYTES vs $SRC_BYTES)" 4
fi

# ---------------------------------------------------------------- identify
identify
if [ "$LIST_ONLY" = "1" ]; then
  printf '\ncandidate(s): %s\n' "${candidates[*]:-none}"
  exit 0
fi
[ "${#candidates[@]}" -eq 1 ] || die "need exactly one card, found ${#candidates[@]} (see --list)" 2
DEV="${candidates[0]}"
check_image

# ---------------------------------------------------------------- mount
mountpoint_of() { lsblk -no MOUNTPOINT "$DEV" 2>/dev/null | head -1 || true; }
do_mount() {
  local mp
  mp=$(udisksctl mount -b "$DEV" 2>/dev/null | sed -n 's/^Mounted \(.*\) at \(.*\)$/\2/p')
  if [ -z "$mp" ]; then
    # A headless root shell has no session for udisks/polkit, and udisksctl then returns
    # nothing even though the device is perfectly mountable — the first real staging run
    # died on exactly that, after copying. Mounting directly is the same operation on the
    # same device, and the read-back still crosses a real unmount.
    mp=$(mktemp -d "${TMPDIR:-/tmp}/xt1-card-mnt.XXXXXX" 2>/dev/null) || mp=""
    if [ -n "$mp" ]; then
      mount "$DEV" "$mp" 2>/dev/null || { rmdir "$mp" 2>/dev/null || true; mp=""; }
    fi
  fi
  [ -n "$mp" ] || mp=$(mountpoint_of)
  printf '%s' "$mp"
}
do_umount() {
  udisksctl unmount -b "$DEV" >/dev/null 2>&1 || umount "$DEV" >/dev/null 2>&1 || true
  local mp; mp=$(mountpoint_of)
  case "$mp" in /tmp/xt1-card-mnt.*) rmdir "$mp" 2>/dev/null || true ;; esac
}

MP=$(mountpoint_of)
if [ -n "$MP" ]; then
  # Taking the mount over is deliberate. The verification below is only a medium read if
  # the device is unmounted and remounted; politely leaving a desktop mount in place, as
  # this script first did, makes the "remount" a no-op and the second hash a page-cache
  # read. The device got here by fingerprint, and it is put back where it was found.
  printf 'note          : %s already mounted at %s — will unmount and remount for the read-back\n' "$DEV" "$MP"
else
  MP=$(do_mount)
fi
[ -n "${MP:-}" ] && [ -d "$MP" ] || die "could not mount $DEV (unmount it in the file manager first)" 2
trap do_umount EXIT

if [ "$WRITE" = "0" ]; then
  avail=$(df -B1 --output=avail "$MP" | tail -1)
  printf 'target        : %s/%s (%s B free)\n\nDRY RUN — re-run with --write.\n' "$MP" "$DEST_NAME" "$avail"
  exit 0
fi

# ---------------------------------------------------------------- copy + verify
stage_into "$MP" "$IMAGE" || exit $?
FIRST=$(hash_dest "$MP")
do_umount

# A fresh mount is what makes the second hash a *medium* reading rather than page cache.
MP=$(do_mount)
[ -n "${MP:-}" ] && [ -d "$MP" ] || die "remounted device has no mountpoint; verify by hand" 4
SECOND=$(hash_dest "$MP")
DST_BYTES=$(stat -c '%s' "$MP/$DEST_NAME")
do_umount; trap - EXIT

printf 'read back     : %s bytes, sha256 %s\n' "$DST_BYTES" "$SECOND"
[ "$SECOND" = "$FIRST" ] || die "hash changed across the remount" 4
[ "$DST_BYTES" = "$SRC_BYTES" ] && [ "$SECOND" = "$SRC_SUM" ] || die "copy did not match the source" 4

cat <<EOF

staged and verified off the medium.
  card    : ${candidate_disks[0]}  ($(lsblk -no SIZE "${candidate_disks[0]}" | head -1), label '${candidate_labels[0]}'), filesystem $DEV
  file    : $DEST_NAME, $DST_BYTES B, sha256 $SECOND

before you flash (docs/FIRST-FLASH.md, docs/FLASH-LOGBOOK.md):
  1. cable OUT — the updater wants the body to itself
  2. power on holding DISP/BACK
  3. fill the logbook row: literal screen wording, NEW shown or not, stopwatch, power state
EOF
