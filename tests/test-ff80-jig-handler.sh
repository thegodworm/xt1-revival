#!/usr/bin/env bash
# D078 — the JIG key/mode handler and its one-shot gate.
#
# Nothing here touches the camera. Two things are checked:
#   1. the handler sends exactly "JIG <op>" through ffjlib's key/mode channel and
#      restores the USB-debug byte afterwards;
#   2. the guard admits exactly "xe2 jig off" under XT1_ALLOW_JIG_OFF=1 and
#      refuses every other form — including "on" with the gate set.
#
# Run: tests/test-ff80-jig-handler.sh
set -u
cd "$(dirname "$0")/.."

TOOL_DIR="${XT1_TOOLS_DIR:-$HOME/.local/xt1-tools}/fffw"
PY="${XT1_PYTHON:-/home/soldierboy/Documents/XT1-Revival/.venv-emu/bin/python}"
[ -x "$PY" ] || PY=python3

fail=0
ok()  { printf '  ok    %s\n' "$*"; }
bad() { printf '  FAIL  %s\n' "$*"; fail=1; }

echo "handler:"
if [ -f "$TOOL_DIR/ff80/ff80_cmd/cmd_exp.py" ]; then
    "$PY" - "$TOOL_DIR" <<'EOF'
import sys, types
tool = sys.argv[1]
sys.path.insert(0, tool + '/ff80')
from ff80_cmd import cmd_exp

class FakeJig:
    def __init__(self): self.calls = []
    def set_config_usb_debug(self, v): self.calls.append(('usb', v)); return 0
    def debug_send_key(self, k, s): self.calls.append(('key', k, s)); return b''

bad = 0
for op in ('off', 'on', 'status'):
    j = FakeJig()
    cmd_exp._exp_jig(j, types.SimpleNamespace(op=op))
    want = [('usb', 1), ('key', 'JIG', op), ('usb', 0)]
    if j.calls != want:
        print('  FAIL  %s sent %r, wanted %r' % (op, j.calls, want)); bad = 1
    else:
        print('  ok    %s -> %r' % (op, want))
sys.exit(1 if bad else 0)
EOF
    [ $? -eq 0 ] || fail=1
else
    echo "  SKIP  fffw not installed at $TOOL_DIR"
fi

echo "guard:"
# 1. the exact command, no gate -> refused before the tool or the device is touched
out=$(tools/ff80-guard.sh xe2 jig off 2>&1); rc=$?
[ "$rc" -eq 6 ] && ok "no gate -> exit 6" || bad "no gate -> exit $rc (wanted 6)"
case "$out" in
    *"One event is authorised"*) ok "refusal names the authorised form" ;;
    *) bad "refusal does not name the authorised form" ;;
esac

# 2. gate set but the wrong event -> still refused
out=$(XT1_ALLOW_JIG_OFF=1 tools/ff80-guard.sh xe2 jig on 2>&1); rc=$?
[ "$rc" -eq 6 ] && ok "on with gate -> refused (6)" || bad "on with gate -> exit $rc (wanted 6)"

# 3. gate set and the exact event -> admitted; stops at the missing tool, not at the gate
out=$(XT1_ALLOW_JIG_OFF=1 FFFW_DIR=/nonexistent tools/ff80-guard.sh xe2 jig off 2>&1); rc=$?
case "$out" in
    *"AUTHORISED — D078"*) ok "off with gate -> authorised" ;;
    *) bad "off with gate -> no authorisation banner" ;;
esac
[ "$rc" -eq 2 ] && ok "stops at the missing tool (2) — nothing reached the camera" \
               || bad "rc=$rc (wanted 2: missing tool, not a write)"

# 4. the barred sibling is untouched
out=$(tools/ff80-guard.sh xe2 key JIG off 2>&1); rc=$?
[ "$rc" -eq 3 ] && ok "xe2 key still barred (3)" || bad "xe2 key -> exit $rc (wanted 3)"

echo
[ "$fail" -eq 0 ] && echo "PASS" || echo "FAIL"
exit "$fail"
