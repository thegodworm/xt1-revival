"""
Command logging — Milestone 02's "command logging" requirement.

This is not decoration. The log is the artifact whose whole job is to be the record of
what was done to the owner's camera, and on 2026-11-05 the shell equivalent of this
file recorded **every invocation as exit 0**, including eight consecutive access
failures, because it read `PIPESTATUS[1]` — the exit code of `tee` — instead of the
tool's (D035). Eight real failures were logged as successes by the component that
exists to tell the truth about them.

So: the exit code written here is the one the subprocess returned, and the full argv
goes in verbatim. If a future reader cannot reconstruct what was run from this log,
the log has failed at its only job.
"""

from __future__ import annotations

import os
import time
from typing import List, Optional, Sequence


class CommandLog:
    """
    Append-only log of camera invocations.

    `CommandLog.disabled()` is a working no-op rather than None, so call sites never
    need to guard on it — a logger you have to check before using is a logger that
    gets skipped on the error path, which is the path that matters.
    """

    def __init__(self, path: Optional[str], *, echo: bool = False) -> None:
        self.path = path
        self.echo = echo
        self._lines: List[str] = []
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self._write(
                f"=== xt1bridge command log opened "
                f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} ===\n"
            )

    @classmethod
    def disabled(cls) -> "CommandLog":
        return cls(None)

    # --- writing ----------------------------------------------------------------

    def _write(self, text: str) -> None:
        self._lines.append(text)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(text)
        if self.echo:
            print(text, end="")

    def record(
        self,
        *,
        label: str,
        argv: Sequence[str],
        exit_code: int,
        output: str,
        duration: float,
    ) -> None:
        stamp = time.strftime("%H:%M:%S")
        body = [
            f"\n--- {stamp} {label} ---\n",
            "argv : " + " ".join(repr(a) if " " in a else a for a in argv) + "\n",
            f"exit : {exit_code}   ({duration:.1f}s)\n",
        ]
        if output.strip():
            body.append("output:\n")
            body.extend(f"  | {line}\n" for line in output.splitlines())
        else:
            # An empty output is itself worth recording explicitly. Silence from the
            # camera and silence from a command that never ran look identical in a
            # log that simply omits the section.
            body.append("output: (none)\n")
        self._write("".join(body))

    def record_decision(self, text: str) -> None:
        """Record a classified outcome alongside the raw invocation it came from."""
        self._write(f"verdict: {text}\n")

    def record_note(self, text: str) -> None:
        self._write(f"note : {text}\n")

    # --- reading ----------------------------------------------------------------

    @property
    def text(self) -> str:
        return "".join(self._lines)
