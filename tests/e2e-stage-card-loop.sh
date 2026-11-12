#!/usr/bin/env bash
# End-to-end test of the REAL staging path (mount → copy → sync → unmount → remount →
# hash → unmount) on a 64 GiB sparse exFAT image attached as a loop device.
#
# Why the stubs: xt1-stage-card.sh deliberately refuses anything whose TYPE is not `disk`,
# so a loop device can never be picked by accident on the real machine. The harness
# substitutes `lsblk`/`udisksctl` only to translate the invented name `/dev/sdX` onto the
# loop device — the filesystem, the mount, the copy and both hash reads are real.
#
# Requires: mkfs.exfat, udisksctl, and permission to set up a loop device as this user
# (no root). If that is refused, the test says SKIP and exits 77 rather than pretending.
set -uo pipefail
cd "$(dirname "$0")/.."

S=tools/xt1-stage-card.sh
IMG=$(mktemp -u /tmp/xt1-card-loop.XXXXXX.img)
BIN=$(mktemp -d)
LOOP=""
MP=""
cleanup() {
  [ -n "$MP" ] && { udisksctl unmount -b "$LOOP" >/dev/null 2>&1 || umount "$MP" 2>/dev/null; }
  [ -n "$LOOP" ] && udisksctl loop-delete -b "$LOOP" >/dev/null 2>&1
  rm -rf "$BIN" "$IMG"
}
trap cleanup EXIT
skip() { printf 'SKIP: %s\n' "$*"; exit 77; }

command -v mkfs.exfat >/dev/null || skip "mkfs.exfat not installed"
command -v udisksctl  >/dev/null || skip "udisksctl not installed"

printf 'e2e: building a 64 GiB sparse exFAT image\n'
truncate -s 64G "$IMG" || skip "could not create the image file"
mkfs.exfat -n disk "$IMG" >/dev/null 2>&1 || skip "mkfs.exfat refused a file image here"

LOOP=$(udisksctl loop-setup -f "$IMG" 2>/dev/null | sed -n 's/.*as \(.*\)\.$/\1/p')
[ -n "$LOOP" ] && [ -b "$LOOP" ] || skip "no permission to set up a loop device without root"
udisksctl mount -b "$LOOP" >/dev/null 2>&1 || skip "could not mount the loop image"
MP=$(lsblk -no MOUNTPOINT "$LOOP" | head -1)
[ -d "${MP:-}" ] || skip "mounted but no mountpoint visible"
printf 'e2e: %s mounted at %s, label %s\n' "$LOOP" "$MP" "$(lsblk -dno LABEL "$LOOP" | head -1)"

# ---------------------------------------------------------------- identity stubs
cat > "$BIN/lsblk" <<'STUB'
#!/usr/bin/env bash
case "$*" in
  "-dno NAME")            echo sdX; exit 0 ;;
  "-dno TYPE /dev/sdX")   echo disk; exit 0 ;;
  "-bdno SIZE /dev/sdX")  echo 68719476736; exit 0 ;;
esac
args=(); for a in "$@"; do args+=("${a//\/dev\/sdX/$E2E_LOOP}"); done
exec /usr/bin/lsblk "${args[@]}"
STUB
cat > "$BIN/udisksctl" <<'STUB'
#!/usr/bin/env bash
args=(); for a in "$@"; do args+=("${a//\/dev\/sdX/$E2E_LOOP}"); done
exec /usr/bin/udisksctl "${args[@]}"
STUB
chmod +x "$BIN/lsblk" "$BIN/udisksctl"

# ---------------------------------------------------------------- run it
printf '\ne2e: running the tool for real\n'
out=$(E2E_LOOP="$LOOP" PATH="$BIN:$PATH" "$S" --write 2>&1); rc=$?
printf '%s\n' "$out" | sed 's/^/  | /'

fail=0
[ "$rc" -eq 0 ] && echo "  ok    exit 0" || { echo "  FAIL  exit $rc"; fail=1; }

# the medium must hold the right bytes, checked independently of the tool's own report
want=$(sha256sum reverse-engineering/firmware/controls/5.57-bad-field/FWUP0005.DAT | cut -d' ' -f1)
udisksctl mount -b "$LOOP" >/dev/null 2>&1
MP=$(lsblk -no MOUNTPOINT "$LOOP" | head -1)
if [ -f "$MP/FWUP0005.DAT" ]; then
  got=$(sha256sum "$MP/FWUP0005.DAT" | cut -d' ' -f1)
  [ "$got" = "$want" ] && echo "  ok    independent read of the mounted medium matches the source" \
                       || { echo "  FAIL  medium hash $got != $want"; fail=1; }
else
  echo "  FAIL  no FWUP0005.DAT on the medium"; fail=1
fi

# exactly one file, so the "one firmware file only" rule holds after the run
n=$(find "$MP" -maxdepth 1 -type f | wc -l)
[ "$n" -eq 1 ] && echo "  ok    one file in the root" || { echo "  FAIL  $n files in the root"; fail=1; }

# the tool must refuse to restage over its own output? it allows the same name by design,
# but a second, different firmware file must block it
printf 'x' > "$MP/SECOND.DAT"
E2E_LOOP="$LOOP" PATH="$BIN:$PATH" "$S" --write >/dev/null 2>&1; rc2=$?
[ "$rc2" -eq 5 ] && echo "  ok    a second .DAT blocks restaging (exit 5)" \
                 || { echo "  FAIL  expected exit 5, got $rc2"; fail=1; }

echo
[ "$fail" -eq 0 ] && { echo "e2e: PASS — the mount/copy/remount/hash path works"; exit 0; }
echo "e2e: FAIL"; exit 1
