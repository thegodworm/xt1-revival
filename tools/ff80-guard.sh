#!/usr/bin/env bash
#
# ff80-guard.sh — the ONLY sanctioned way this project invokes fffw's `ff80` tool.
#
# Why a wrapper exists at all: `ff80` is one binary containing both
#   `cfgdata dump`   — reads config data, writes nothing
# and
#   `xe2 firmware`   — uploads firmware to the camera
#   `cfgdata save`   — commits the config RAM copy to EEPROM
#   `ram write`, `rtc write`, `xe2 hack load/exec` — write to a live camera
#
# D029 bars the second group outright. D030 stages approval so that a yes to one
# command is not a yes to the tool. A typo must not be able to cross that line, so
# the allowlist lives here and is checked before the tool is ever started.
#
# Usage:  tools/ff80-guard.sh info
#         tools/ff80-guard.sh cfgdata dump -o out.bin
#
# Every invocation is logged to protocol/jig/logs/ with its full argv, exit code
# and output, so what was run against the camera is auditable afterwards.

set -uo pipefail

VID=04cb
PID=ff80

# Absolute, NOT $HOME-relative. The agent's $HOME is a per-run temp directory that is
# destroyed between runs, so the first fffw clone (and its venv) vanished with the run
# that made it and the guard then reported "fffw not found". Anything that must survive
# a run boundary lives under the real user's home. (D035)
XT1_TOOLS="${XT1_TOOLS_DIR:-/home/thegodworm/.local/xt1-tools}"
FFFW="${FFFW_DIR:-$XT1_TOOLS/fffw}"
PYTHON="${XT1_PYTHON:-$XT1_TOOLS/venv-fffw/bin/python}"

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$REPO/protocol/jig/logs"

# ---------------------------------------------------------------------------
# The allowlist. Matched against the joined command words, longest first.
#
# "reads_only"   — verified by source reading to issue no write of any kind
# "ram_cfg_byte" — writes ONE byte to the config RAM copy (tag 0xf7, the USB
#                  debug-enable flag) and restores the previous value afterwards.
#                  write_config_data()'s own comment is "write data to RAM";
#                  persisting needs `cfgdata save`, which is barred. Not read-only,
#                  and therefore requires its own explicit board approval.
# ---------------------------------------------------------------------------
declare -A ALLOW=(
    ["info"]="reads_only"
    ["ping"]="reads_only"
    ["cfgdata read"]="reads_only"
    ["cfgdata dump"]="reads_only"
    # `ram read`/`ram dump` copy memory out and write nothing. They were missing from
    # this list until 2026-11-16, which meant the sanctioned path could not even look at
    # the address rung 2 would write to. `ram write` stays in BARRED.
    ["ram read"]="reads_only"
    ["ram dump"]="reads_only"
    # D078: the only write-shaped service command besides the patch site, and
    # only in its `off` form — the form is checked below, not here.
    ["xe2 jig"]="jig_off"
    ["dummy"]="reads_only"
    ["bootrom"]="ram_cfg_byte"
    ["syslog"]="ram_cfg_byte"
    ["diagdata"]="ram_cfg_byte"
)

# Commands that must never run, with the reason printed back. Belt and braces:
# anything not in ALLOW is refused anyway, but naming these makes the refusal
# message useful instead of generic.
declare -A BARRED=(
    ["cfgdata write"]="writes the config RAM copy at an arbitrary offset (D029)"
    ["cfgdata save"]="commits config RAM to EEPROM — irreversible (D029)"
    ["cfgdata load"]="overwrites the config RAM copy from NVRAM (D029)"
    ["ram write"]="writes live camera RAM (D029, safety rule 3)"
    ["rtc write"]="writes the real-time clock (D029)"
    ["rtc reset"]="resets the real-time clock (D029)"
    ["xe2 firmware"]="UPLOADS FIRMWARE. The one action that bricked an X-T1 on 5.52 (D029)"
    ["xe2 save"]="saves config data to EEP (D029)"
    ["xe2 load"]="loads factory config data from EEP (D029)"
    ["xe2 hack"]="loads and executes code on the camera (D029)"
    ["xe2 key"]="injects key events (D029 — a write, however harmless it looks)"
    ["echo"]="sends data to the camera as a pre-firmware-update check (D029)"
)

die() { echo "ff80-guard: $*" >&2; exit 2; }

[ $# -ge 1 ] || die "no command given. Try: info | ping | cfgdata dump -o FILE"

# Build the longest leading run of non-option words as the command key.
words=()
for a in "$@"; do
    case "$a" in -*) break ;; esac
    words+=("$a")
done
[ ${#words[@]} -ge 1 ] || die "first argument looks like an option, not a command"

# ---------------------------------------------------------------------------
# D077 rung 2 — the one authorised RAM write, matched exactly.
#
# The gate is not "allow ram write": it is "allow these four bytes at this
# address". A typo in either is refused here, before the tool starts, and the
# audit block below logs the full command either way.
#
#   0x01adb588   F084: the site is live there, holding 97 54 00 eb (bl 0x01af07ec)
#   404800EB     the patch: bl 0x01aed690 (the drive controller, F074)
# ---------------------------------------------------------------------------
PATCH_ADDR="0x01adb588"
PATCH_DATA="404800EB"
patch_site_write=0
if [ "${1:-}" = "ram" ] && [ "${2:-}" = "write" ]; then
    a_lc="$(printf '%s' "${3:-}" | tr '[:upper:]' '[:lower:]')"
    d_uc="$(printf '%s' "${4:-}" | tr '[:lower:]' '[:upper:]')"
    if [ "$a_lc" = "$PATCH_ADDR" ] && [ "$d_uc" = "$PATCH_DATA" ]; then
        patch_site_write=1
    fi
fi
if [ "$patch_site_write" = 1 ] && [ "${XT1_ALLOW_RAM_PATCH_SITE:-0}" != "1" ]; then
    cat >&2 <<EOF
ff80-guard: REFUSED — the patch-site write needs its own approval.

  You asked for exactly the authorised rung-2 write:
      ram write $PATCH_ADDR $PATCH_DATA

  It is still a write to live RAM, so the gate must be set for this invocation:
      XT1_ALLOW_RAM_PATCH_SITE=1 tools/ff80-guard.sh ram write $PATCH_ADDR $PATCH_DATA

  Nothing was sent. (D077 rung 2)
EOF
    exit 4
fi

key=""
mode=""
# Longest match first: "cfgdata dump" must win over "cfgdata".
for ((n=${#words[@]}; n>=1; n--)); do
    cand="$(IFS=' '; echo "${words[*]:0:n}")"
    if [ -n "${BARRED[$cand]+x}" ]; then
        # One tuple is carved out of `ram write`, and only that one (D077 rung 2).
        if [ "$cand" = "ram write" ] && [ "$patch_site_write" = 1 ] \
           && [ "${XT1_ALLOW_RAM_PATCH_SITE:-0}" = "1" ]; then
            key="$cand"; mode="patch_site"
            continue
        fi
        echo "ff80-guard: REFUSED — '$cand'" >&2
        echo "  ${BARRED[$cand]}" >&2
        if [ "$cand" = "ram write" ]; then
            echo "  Only ONE RAM write is authorised (D077 rung 2):" >&2
            echo "      ram write $PATCH_ADDR $PATCH_DATA" >&2
            echo "  with XT1_ALLOW_RAM_PATCH_SITE=1. Got address '${3:-}' data '${4:-}'." >&2
        fi
        echo "  This is barred by decision D029 and is not unlocked by any current approval." >&2
        exit 3
    fi
    if [ -n "${ALLOW[$cand]+x}" ] && [ -z "$key" ]; then
        key="$cand"; mode="${ALLOW[$cand]}"
    fi
done

[ -n "$key" ] || die "'${words[0]}' is not on the allowlist. Allowed: ${!ALLOW[*]}"

if [ "$mode" = "patch_site" ]; then
    cat >&2 <<EOF
ff80-guard: AUTHORISED — D077 rung 2, one four-byte RAM write
  address : $PATCH_ADDR
  data    : $PATCH_DATA   (bl 0x01aed690 replacing bl 0x01af07ec)
  effect  : no storage is touched; the next power cycle discards it
EOF
fi

if [ "$mode" = "jig_off" ]; then
    if [ $# -ne 3 ] || [ "${3:-}" != "off" ] || [ "${XT1_ALLOW_JIG_OFF:-0}" != "1" ]; then
        cat >&2 <<EOF
ff80-guard: REFUSED — '$key' needs its own approval (D078).

  It sends a named key/mode event into the firmware's debug interpreter:

      JIG <on|off>

  That is the only mechanism by which the body could be handed back to its
  camera application without a power cycle — and therefore the only way a RAM
  patch could ever be seen at all (F085).

  One event is authorised, and only this one:
      XT1_ALLOW_JIG_OFF=1 tools/ff80-guard.sh xe2 jig off

  Got: ${*:3}$( [ $# -lt 3 ] && echo ' (nothing)' )
EOF
        exit 6
    fi
    cat >&2 <<EOF
ff80-guard: AUTHORISED — D078, one JIG key/mode event
  sends : JIG off
  effect: asks the firmware to leave jig mode without a reset. The event itself
          writes no storage; if it is honoured, 04cb:ff80 leaves the bus.
EOF
fi

if [ "$mode" = "ram_cfg_byte" ] && [ "${XT1_ALLOW_CFG_RAM_BYTE:-0}" != "1" ]; then
    cat >&2 <<EOF
ff80-guard: REFUSED — '$key' is not read-only.

  It calls set_config_usb_debug(1), which writes one byte (tag 0xf7, the USB
  debug-enable flag) to the camera's config RAM copy, and restores the previous
  value when it finishes. write_config_data()'s own comment is "write data to
  RAM"; persisting it would need 'cfgdata save', which is barred by D029.

  So the exposure is a non-persistent one-byte flag, not a read. That is a
  smaller risk than flashing and a larger one than zero, which is exactly the
  kind of difference the board should get to decide rather than have assumed.

  The board approved "all read-only commands" on the understanding that every
  one of them only reads. That was my description and it was wrong for this
  command. It needs its own yes.

  If that yes has been given:  XT1_ALLOW_CFG_RAM_BYTE=1 $0 $*
EOF
    exit 4
fi

[ -d "$FFFW" ]   || die "fffw not found at $FFFW (set FFFW_DIR)"
[ -x "$PYTHON" ] || die "python not found at $PYTHON (set XT1_PYTHON)"

if ! lsusb | grep -qi "$VID:$PID"; then
    echo "ff80-guard: camera is not in jig mode — $VID:$PID is not on the bus." >&2
    if lsusb | grep -qi "$VID:02bf"; then
        echo "  It IS on the bus in normal PTP mode. Power it off, then on holding" >&2
        echo "  Shutter + Up to enter service mode." >&2
    else
        echo "  No Fujifilm device on the bus at all." >&2
    fi
    exit 5
fi

mkdir -p "$LOG_DIR"
stamp="$(date +%Y%m%d-%H%M%S)"
slug="$(printf '%s' "$key" | tr ' ' '-')"
LOG="$LOG_DIR/$stamp-$slug.log"

{
    echo "=== ff80-guard ==="
    echo "when   : $(date -Iseconds)"
    echo "command: $*"
    echo "key    : $key"
    echo "mode   : $mode"
    echo "device : $(lsusb | grep -i "$VID:$PID")"
    echo "fffw   : $(git -c safe.directory="$FFFW" -C "$FFFW" rev-parse --short HEAD 2>/dev/null || echo unknown)"
    echo "==="
} | tee "$LOG"

# fffw's ff80 is run as a package directory, and its modules import each other by
# bare name, so the package dir must be on sys.path.
PYTHONPATH="$FFFW/ff80:${PYTHONPATH:-}" "$PYTHON" "$FFFW/ff80" "$@" 2>&1 | tee -a "$LOG"
# Index 0 is the tool; index 1 is tee, which succeeds whatever the tool did. Reading
# [1] made every invocation log "exit 0" — including the LIBUSB_ERROR_ACCESS failures
# at 20:11–20:15, which is a failed command recorded as a success in the audit log.
rc=${PIPESTATUS[0]}

echo "=== exit $rc ===" | tee -a "$LOG"
echo "log: $LOG"
exit "$rc"
