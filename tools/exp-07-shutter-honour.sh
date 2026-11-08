#!/usr/bin/env bash
#
# Experiment 7 — Does the camera's OWN shutter button honour a host-written ISO?
#
# This is the most important experiment left in the project, and it decides the
# product's shape rather than merely adding a fact:
#
#   EXIF shows the written ISO  -> an ESP32 accessory makes this a normally
#                                  usable camera. Objective #1 fully solved.
#   EXIF shows the dial value   -> the physical release re-reads the dial, and
#                                  the end state is a tethered studio rig.
#
# F005 proved the camera exposes frames at a host-written ISO -- but every one of
# those frames was triggered by the HOST via 0x100E InitiateCapture. Nobody has
# raised the camera and pressed its own button. That is the whole of this test.
#
# Protocol: docs/EXPERIMENTS.md -> Experiment 7
# Recording rules: D015 (EXIF is the only proof) and D019 (requested vs observed
# side by side, with an explicit match verdict; mismatch is a THIRD outcome).
#
# Requires: camera in PC SHOOT FIXED, plugged in, powered on, a card in the slot,
# and a lens that can actually expose a frame. Interactive -- refuses to run
# unattended, because steps 3 and 4 are the user's hands and eyes.

set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
# shellcheck source=tools/xt1-env.sh
source tools/xt1-env.sh || exit 1

# A value no dial detent and no previous session used, so the number's origin is
# unambiguous. 320 is in the camera's enumeration, is not a full-stop value, and
# was never written in F005 (which used 400, 200 and Auto).
ISO_TARGET="${ISO_TARGET:-320}"

RUN="exp-07-$(date +%Y%m%d-%H%M%S)"
OUT="$XT1_LOG_DIR/$RUN"
mkdir -p "$OUT"

# An aborted run (no camera, wrong USB mode, operator says no) must not leave an
# empty directory behind pretending to be a session that happened. Every run that
# actually touched the camera writes at least one file, so "empty" is an exact
# test for "nothing happened".
#
# The second clause chains the env's hand-back reminder (D053), which this trap would
# otherwise replace silently -- xt1-env.sh is sourced above and installs its own.
trap 'rmdir "$OUT" 2>/dev/null; xt1-handback-reminder' EXIT

say()  { printf '\n\033[1m%s\033[0m\n' "$*"; }
note() { printf '  %s\n' "$*"; }
run()  { note "\$ $*"; "$@"; }

if [ ! -t 0 ]; then
    echo "exp-07: stdin is not a terminal." >&2
    echo "This experiment needs a human to look at the camera and press its" >&2
    echo "shutter button. It will not fake either. Run it interactively." >&2
    exit 2
fi

say "Experiment 7 — does the camera's own shutter button honour a host ISO write?"
note "log directory : $OUT"
note "target ISO    : $ISO_TARGET"
note "nothing is written to the camera until you confirm below"

# ---------------------------------------------------------------- preconditions

say "Step 0 — is the camera there?"
if ! lsusb | grep -qi "$XT1_USB_VID:$XT1_USB_PID"; then
    echo "  X-T1 ($XT1_USB_VID:$XT1_USB_PID) is NOT on the USB bus." >&2
    echo "  Plug it in, power it on, and re-run. Nothing was changed." >&2
    exit 1
fi
note "X-T1 present on the USB bus"
lsusb | grep -i "$XT1_USB_VID:$XT1_USB_PID" | tee "$OUT/00-lsusb.txt"

say "Step 0b — confirm the USB mode"
cat <<'MODE'
  Per D013 this project only uses PC SHOOT FIXED. In MTP(PTP) the camera
  presents 4 properties and no capture at all, and this experiment would
  produce a meaningless negative that looks exactly like a verdict (D009).

  On the camera:  MENU -> SET UP -> CONNECTION SETTING -> PC CONNECTION MODE
MODE
read -r -p "  Is the camera in PC SHOOT FIXED? [yes/no] " mode_ok
if [ "$mode_ok" != "yes" ]; then
    echo "  Stopping. Set PC SHOOT FIXED, re-seat the cable, and re-run." >&2
    exit 1
fi
echo "PC SHOOT FIXED (operator-confirmed)" > "$OUT/00-usb-mode.txt"

# ------------------------------------------------------------------- base state

say "Step 1 — what does the camera report ISO as right now?"
note "recorded before any write, so the before/after pair is honest"
run xt1-gphoto2 --get-config iso 2>&1 | tee "$OUT/01-iso-before.txt"
ISO_BEFORE="$(grep -E '^Current:' "$OUT/01-iso-before.txt" | head -1 | sed 's/^Current: *//')"
note "ISO before = ${ISO_BEFORE:-<unreadable>}"

cat <<'DISPLAY'

  Also worth having, and nobody has recorded it yet: what does the camera's
  own display show for ISO at this moment? (F005 limitation 2.)
DISPLAY
read -r -p "  Camera display shows ISO = " disp_before
printf 'before write, camera display showed: %s\n' "$disp_before" \
    > "$OUT/01b-display-before.txt"

# ------------------------------------------------------------------- the write

say "Step 2 — write ISO $ISO_TARGET and read it back in the same session"
note "handover and write share one invocation, per D008"
run xt1-gphoto2 \
    --set-config prioritymode=USB \
    --set-config "iso=$ISO_TARGET" \
    --get-config iso 2>&1 | tee "$OUT/02-write.txt"

ISO_READBACK="$(grep -E '^Current:' "$OUT/02-write.txt" | tail -1 | sed 's/^Current: *//')"
note "requested = $ISO_TARGET   observed = ${ISO_READBACK:-<unreadable>}"
if [ "$ISO_READBACK" != "$ISO_TARGET" ]; then
    note "MISMATCH at the read-back stage -- unexpected; F005 had this working."
    note "Continuing anyway: the EXIF is the authority, not this read-back."
fi

say "Step 2b — what does the display show NOW, after the write?"
cat <<'DISPLAY2'
  This is the datum that decides whether the ESP32's OLED is the only feedback
  surface or a redundant one. If the camera's display tracks host writes, the
  controller can show the camera's truth. If it keeps showing 6400, the OLED is
  the only honest display and the camera's own readout is actively misleading.
DISPLAY2
read -r -p "  Camera display now shows ISO = " disp_after
printf 'after writing %s, camera display showed: %s\n' "$ISO_TARGET" "$disp_after" \
    > "$OUT/02b-display-after.txt"

# ------------------------------------------------------- the actual experiment

say "Step 3 — THE EXPERIMENT. Press the camera's own shutter button."
cat <<'TETHER'
  A tethered session is about to open and wait. While it waits, the host holds
  PTP authority -- which is exactly the condition under question.

  When it says it is waiting:
    1. Aim the camera at something with light in it (the frame's content does
       not matter; its EXIF does).
    2. Press the CAMERA'S OWN shutter button. Not a remote, not the host.
    3. The frame downloads here automatically.
    4. Then press Ctrl-C to close the session.

  If the shutter feels inert, that is itself a finding -- the open session may
  block the physical release. Note it and Ctrl-C out.
TETHER
read -r -p "  Ready? [yes/no] " ready
if [ "$ready" != "yes" ]; then
    echo "  Stopping before the capture. ISO was left at $ISO_TARGET." >&2
    echo "  Log: $OUT" >&2
    exit 1
fi

say "Opening tethered session — press the camera's shutter now"
# --capture-tethered blocks until Ctrl-C; the ISO write is repeated inside this
# invocation so the value cannot have been dropped at a session boundary.
xt1-gphoto2 \
    --set-config prioritymode=USB \
    --set-config "iso=$ISO_TARGET" \
    --capture-tethered \
    --filename "$OUT/frame-shutter-%n.%C" 2>&1 | tee "$OUT/03-tethered.txt"

# ------------------------------------------------------------------- the verdict

say "Step 4 — the EXIF, which is the only thing that settles this"
shopt -s nullglob
frames=("$OUT"/frame-shutter-*)
shopt -u nullglob

if [ ${#frames[@]} -eq 0 ]; then
    cat <<'NOFRAME'
  No frame was downloaded.

  VERDICT: INCONCLUSIVE -- not a negative result.

  Either the shutter was never pressed, or the physical release is inert while a
  tethered session is open. Those are very different findings and this script
  will not guess between them. If the shutter felt dead, record that: it would
  mean the write and the shooting have to be separated in time, which changes the
  controller's design but does not sink it.
NOFRAME
    printf 'no frame downloaded; inconclusive\n' > "$OUT/04-verdict.txt"
    note "log: $OUT"
    exit 0
fi

for f in "${frames[@]}"; do
    note "frame: $f"
    exiftool -ISO -ExposureTime -ExposureProgram -Model -Software "$f" \
        2>&1 | tee -a "$OUT/04-exif.txt"
done

ISO_EXIF="$(exiftool -s3 -ISO "${frames[0]}" 2>/dev/null | head -1 | tr -d ' ')"

say "VERDICT"
{
    printf 'requested ISO      : %s\n' "$ISO_TARGET"
    printf 'in-session readback: %s\n' "${ISO_READBACK:-<unreadable>}"
    printf 'ISO before session : %s\n' "${ISO_BEFORE:-<unreadable>}"
    printf 'display before     : %s\n' "$disp_before"
    printf 'display after write: %s\n' "$disp_after"
    printf 'EXIF of the frame  : %s\n' "${ISO_EXIF:-<unreadable>}"
    printf 'triggered by       : the camera physical shutter button\n'
    echo
    if [ -z "$ISO_EXIF" ]; then
        echo 'OUTCOME: UNREADABLE -- exiftool gave no ISO. Check the frame by hand.'
        echo 'Do NOT record this as either a pass or a fail.'
    elif [ "$ISO_EXIF" = "$ISO_TARGET" ]; then
        cat <<'PASS'
OUTCOME: HONOURED. Confirmed.

The camera's own shutter button exposed a frame at the host-written ISO. The
physical release does not re-read the dead dial. Objective #1 is fully solved:
an ESP32 accessory restores a normally usable camera, not a tethered rig.

Next: Milestone 02, the Python bridge.
PASS
    else
        cat <<PASS2
OUTCOME: NOT HONOURED by the physical release.

The frame came back at $ISO_EXIF, not $ISO_TARGET. The host write held over
InitiateCapture (F005) but not over the camera's own shutter, so the release
path re-reads the dial.

This is a real result, not a failure of the project. It means the deliverable is
a tethered configuration rather than a walk-around camera. Record it as Disproved
for the accessory shape and keep F005's confirmed route -- host-triggered capture
at a host-chosen ISO still works, and that is still a usable camera.
PASS2
    fi
} | tee "$OUT/04-verdict.txt"

# -------------------------------------------------------------- disconnect case

say "Step 5 (optional) — does the value survive an unplug?"
cat <<'UNPLUG'
  F005 observed that a host-written ISO does not persist across a HOST session
  boundary. The physical-reconnect case is untested and needs a hand on the cable.

  If you want it now: unplug the cable, press the shutter once more, then
  re-connect and I will read that frame off the card. Otherwise skip -- it is
  recorded as an open item either way.
UNPLUG
read -r -p "  Test the unplug case now? [yes/skip] " do_unplug
if [ "$do_unplug" = "yes" ]; then
    read -r -p "  Unplugged, shutter pressed, and re-connected? [yes] " _
    xt1-release-camera
    run xt1-gphoto2 --list-files 2>&1 | tee "$OUT/05-files-after-unplug.txt"
    note "download the newest frame by hand and check its EXIF ISO:"
    note "  xt1-gphoto2 --get-file <N> --filename $OUT/frame-unplugged.jpg"
else
    printf 'unplug case not tested in this run\n' > "$OUT/05-unplug-skipped.txt"
fi

# -------------------------------------------------------------------- restore

say "Step 6 — restore ISO, and VERIFY the restore"
note "D019: a restore step is an experiment step. F005's restore log was empty,"
note "which is how an unverified restore got reported as verified. Not again."
if [ -n "${ISO_BEFORE:-}" ]; then
    run xt1-gphoto2 \
        --set-config prioritymode=USB \
        --set-config "iso=$ISO_BEFORE" \
        --get-config iso 2>&1 | tee "$OUT/06-restore.txt"
    ISO_RESTORED="$(grep -E '^Current:' "$OUT/06-restore.txt" | tail -1 | sed 's/^Current: *//')"
    if [ "$ISO_RESTORED" = "$ISO_BEFORE" ]; then
        note "restore verified: ISO back to $ISO_BEFORE"
    else
        note "RESTORE NOT VERIFIED: wanted $ISO_BEFORE, read '${ISO_RESTORED:-<none>}'"
        note "Say so in the finding. Do not claim the camera was put back."
    fi
    [ -s "$OUT/06-restore.txt" ] || note "WARNING: restore log is empty -- treat as unverified"
else
    note "ISO before was unreadable, so there is nothing to restore it to."
    note "Set ISO by hand on the next session if it matters."
fi

say "Done"
note "verdict : $OUT/04-verdict.txt"
note "evidence: $OUT"
note "Record into docs/findings/ and update the capability matrix per D019."
