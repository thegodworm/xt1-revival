"""
Fixture loading.

The fixtures are **the project's own logs**, read in place from protocol/usb-ptp/logs/
and logs/ rather than copied into a tests/data directory. Copies would drift, and the
value of these files is that they are the camera's actual words with a provenance
trail — a copy is just a string literal with extra steps.

`fixture()` raises rather than returning empty text for a missing file. A test that
silently receives "" asserts things about a parser that was handed nothing, which is
this project's recurring mistake in miniature.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
#: host/python/tests -> repo root
REPO_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))

# Make the package importable without an install step. No venv, no pip, no sudo —
# consistent with how the rest of this project's tooling is staged (D001).
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..")))


def fixture(relative: str, *, root: str = "protocol/usb-ptp/logs") -> str:
    path = os.path.join(REPO_ROOT, root, relative)
    if not os.path.isfile(path):
        # Try a recursive search before giving up: logs live in dated directories and
        # the exact parent is not always worth hard-coding into a test.
        base = os.path.join(REPO_ROOT, root)
        for dirpath, _dirs, files in os.walk(base):
            if os.path.basename(relative) in files:
                path = os.path.join(dirpath, os.path.basename(relative))
                break
        else:
            raise FileNotFoundError(
                f"fixture not found: {relative!r} under {root!r}. These are the "
                f"project's real logs; if one has been moved, update the test rather "
                f"than substituting invented output."
            )
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()
