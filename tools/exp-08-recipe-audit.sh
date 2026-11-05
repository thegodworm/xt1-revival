#!/usr/bin/env bash
#
# Experiment 8 (stage 1) — READ-ONLY audit of the film-recipe surface.
#
# Two jobs, both of which must happen before anything is written:
#
#   1. Establish what the camera's image settings ACTUALLY are right now. F005
#      reported a restore as "verified by read-back" when its log was empty, so
#      the project's record of this camera's state is untrustworthy and has to be
#      re-derived from the camera rather than from the previous finding.
#
#   2. Capture the full GetDevicePropDesc enumeration of 0xD01C (noise
#      reduction). F005 wrote 0 and got back "+2 (strong)", so its scale is
#      unknown, and the capability matrix flags that a recipe layer built on the
#      steps-of-10 assumption would silently set strong NR for a recipe asking
#      for low. The enumeration is the thing that resolves it.
#
# This script WRITES NOTHING. Deciding target values from the enumerations is a
# separate, explicit step -- per safety rule 6 and the standing rule that a
# property appearing in a listing is not evidence it is writable.
#
# Usage: tools/exp-08-recipe-audit.sh

set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
# shellcheck source=tools/xt1-env.sh
source tools/xt1-env.sh >/dev/null 2>&1 || exit 1

OUT="${1:-$XT1_LOG_DIR/exp-08-audit-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$OUT/run.log"; }

if ! lsusb | grep -qi "$XT1_USB_VID:$XT1_USB_PID"; then
    log "camera not on the USB bus -- nothing read, nothing written"
    exit 1
fi

# Named key where one exists, raw /main/other/<code> where it does not. The
# plausible names for the six unnamed ones are rejected outright, and gphoto2
# continues past the rejection, so a wrong name loses the datum in silence.
PROPS=(
    "iso|iso|ISO"
    "filmsimulation|filmsimulation|Film simulation"
    "whitebalance|whitebalance|White balance"
    "expprogram|expprogram|Exposure program"
    "/main/other/d320|d320|Highlight tone"
    "/main/other/d321|d321|Shadow tone"
    "/main/other/d008|d008|Colour"
    "/main/other/5015|5015|Sharpness"
    "/main/other/d01c|d01c|Noise reduction"
    "/main/other/d007|d007|Dynamic range"
)

log "reading ${#PROPS[@]} properties, one invocation each so a single refusal"
log "cannot take the others down with it"

summary="$OUT/SUMMARY.md"
{
    printf '# Recipe-surface audit — %s\n\n' "$(date -Iseconds)"
    printf 'Read-only. Nothing was written to the camera.\n\n'
    printf '| Property | Path | Current | Read OK |\n'
    printf '|---|---|---|---|\n'
} > "$summary"

for entry in "${PROPS[@]}"; do
    IFS='|' read -r path slug label <<< "$entry"
    f="$OUT/prop-$slug.txt"
    xt1-gphoto2 --get-config "$path" > "$f" 2>&1
    if grep -q "not found in configuration tree" "$f"; then
        cur="<key rejected>"; ok="NO — bad key name"
    elif grep -qE '^\*\*\* Error' "$f"; then
        cur="<error>"; ok="NO — camera refused"
    else
        cur="$(grep -E '^Current:' "$f" | head -1 | sed 's/^Current: *//')"
        [ -n "$cur" ] || cur="<no Current line>"
        ok="yes"
    fi
    printf '| %s | `%s` | `%s` | %s |\n' "$label" "$path" "$cur" "$ok" >> "$summary"
    log "$label = $cur ($ok)"
done

# The whole point of stage 1: the NR enumeration, printed in full.
{
    printf '\n## 0xD01C noise reduction — the enumeration F005 needed and did not have\n\n'
    printf '```\n'
    cat "$OUT/prop-d01c.txt"
    printf '```\n\n'
    printf '## 0xD007 dynamic range\n\n```\n'
    cat "$OUT/prop-d007.txt"
    printf '```\n'
} >> "$summary"

log "summary: $summary"
cat "$summary"
