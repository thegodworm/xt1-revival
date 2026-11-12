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

# ---------------------------------------------------------------- 5. real host, no card
out=$("$S" --list 2>&1); rc=$?
check 0 "$rc" "--list succeeds with no card attached"
printf '%s' "$out" | grep -q 'REFUSE: Ventoy install media' && ok "the Ventoy stick on this host is named and refused" \
  || bad "Ventoy not refused (or not present — check by hand)"
printf '%s' "$out" | grep -q 'CANDIDATE' && bad "something was accepted as the card" || ok "no device accepted as the card"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
