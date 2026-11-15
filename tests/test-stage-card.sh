#!/usr/bin/env bash
# Unit tests for tools/xt1-stage-card.sh. No block device, no card, no camera.
# Each case asserts an exit code AND the filesystem state, because a guard that exits 5
# after copying would pass a code-only test while having already written the card.
set -uo pipefail
cd "$(dirname "$0")/.."

S=tools/xt1-stage-card.sh
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
pass=0; fail=0
ok()  { printf '  ok    %s\n' "$*"; pass=$((pass+1)); }
bad() { printf '  FAIL  %s\n' "$*"; fail=$((fail+1)); }
check() { local want=$1 got=$2 msg=$3; [ "$want" = "$got" ] && ok "$msg" || bad "$msg (want $want, got $got)"; }

printf 'test-stage-card: %s\n\n' "$S"

# ---------------------------------------------------------------- 1. happy path
out=$("$S" --simulate "$TMP/card1" 2>&1); rc=$?
check 0 "$rc" "simulated copy exits 0"
[ -f "$TMP/card1/FWUP0005.DAT" ] && ok "file landed under the expected name" || bad "file missing"
want=$(sha256sum reverse-engineering/firmware/controls/5.57-bad-field/FWUP0005.DAT | cut -d' ' -f1)
got=$(sha256sum "$TMP/card1/FWUP0005.DAT" | cut -d' ' -f1)
check "$want" "$got" "copied bytes identical to source"
printf '%s' "$out" | grep -q 'identical to source' && ok "verify line printed" || bad "verify line missing"

# ---------------------------------------------------------------- 2. one file only
mkdir -p "$TMP/card2"; printf 'x' > "$TMP/card2/OTHER.DAT"
out=$("$S" --simulate "$TMP/card2" 2>&1); rc=$?
check 5 "$rc" "stray .DAT in the root is refused"
[ -f "$TMP/card2/FWUP0005.DAT" ] && bad "copied anyway — guard fired after the write" || ok "nothing was copied"

# unlisted extension is allowed through (only .dat/.bin are firmware candidates)
printf 'x' > "$TMP/card2/OTHER.DAT"
mkdir -p "$TMP/card3"; printf 'readme' > "$TMP/card3/README.TXT"
"$S" --simulate "$TMP/card3" >/dev/null 2>&1
check 0 "$?" "an unrelated .TXT does not block staging"

# ---------------------------------------------------------------- 3. the control must stay wrong
cp reverse-engineering/firmware/controls/5.57-bad-field/FWUP0005.DAT "$TMP/not-the-control.dat"
printf '\x6a' | dd of="$TMP/not-the-control.dat" bs=1 seek=$((0x20d)) conv=notrunc status=none
out=$(IMAGE="$TMP/not-the-control.dat" "$S" --simulate "$TMP/card4" 2>&1); rc=$?
check 3 "$rc" "a control whose field was 'corrected' is refused"
printf '%s' "$out" | grep -q 'expected 217a9a7b' && ok "refusal names the expected field" || bad "refusal reason not printed"
[ -d "$TMP/card4" ] && [ -f "$TMP/card4/FWUP0005.DAT" ] && bad "wrote despite refusing" || ok "nothing written"

# ---------------------------------------------------------------- 4. missing image
out=$(IMAGE=/nonexistent "$S" --simulate "$TMP/card5" 2>&1); rc=$?
check 3 "$rc" "unreadable image exits 3"

# ---------------------------------------------------------------- 5. real host
# This used to assert "nothing accepted as the card", which only held while the bench had no
# card attached. A genuine card may be present now, so what must still hold is that nothing
# OTHER than the card fingerprint (exFAT + label 'disk' + 32-128 GiB, on the disk or its one
# partition) is accepted. Verified per candidate rather than assumed from an empty bench.
out=$("$S" --list 2>&1); rc=$?
check 0 "$rc" "--list succeeds"
printf '%s' "$out" | grep -q 'REFUSE: Ventoy install media' && ok "the Ventoy stick on this host is named and refused" \
  || bad "Ventoy not refused (or not present — check by hand)"
unexpected=0; seen=0
for dev in $(printf '%s' "$out" | awk '$6 == "CANDIDATE" {print "/dev/"$1}'); do
  seen=$((seen+1))
  fs=$(lsblk -dno FSTYPE "$dev" 2>/dev/null); lb=$(lsblk -dno LABEL "$dev" 2>/dev/null)
  if [ -z "$fs" ]; then
    parts=$(lsblk -lno NAME,FSTYPE "$dev" 2>/dev/null | awk -v s="$(basename "$dev")" '$1 != s && $2 != "" {print $1}')
    if [ "$(printf '%s\n' "$parts" | grep -c .)" -eq 1 ]; then
      fs=$(lsblk -dno FSTYPE "/dev/$parts"); lb=$(lsblk -dno LABEL "/dev/$parts")
    fi
  fi
  if [ "$fs" = "exfat" ] && [ "$lb" = "disk" ]; then
    ok "accepted $dev matches the card fingerprint"
  else
    unexpected=1; bad "accepted a non-card device: $dev ($fs/${lb:-no label})"
  fi
done
[ "$seen" -eq 0 ] && ok "no device accepted as the card"
[ "$unexpected" -eq 0 ] && ok "nothing outside the card fingerprint accepted"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
