#!/usr/bin/env bash
# Run the bridge's test suite.
#
#   host/python/run-tests.sh
#
# WHY THIS EXISTS RATHER THAN "just run unittest"
#
#   The tests import `fixtures` as a sibling module, and `fixtures` is what puts the
#   package on sys.path — so there is no install step, no venv and no pip, consistent with
#   how the rest of this project's tooling is staged (D001). The cost of that choice is
#   that `python3 -m unittest discover` must be run from inside tests/, because unittest
#   refuses a start directory that is not importable:
#
#       ImportError: Start directory is not importable: '.../host/python/tests'
#
#   That error reads like the suite is broken rather than like the command is wrong, which
#   is the same shape as the ENOENT that cost a round trip in D034. So the invocation is a
#   script instead of a sentence in a README.
#
# pytest is NOT required and is not installed on this host. Standard library only.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$HERE/tests"
exec python3 -m unittest discover -p "test_*.py" "$@"
