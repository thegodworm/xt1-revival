"""
The USB PTP backend: gphoto2's CLI, driven over subprocess.

Why the CLI and not the libgphoto2 Python bindings. The bindings would need a compiler
and a package install; this host has no usable sudo, and the project's existing
tooling already runs gphoto2 from a user-local prefix unpacked out of a .deb (D001).
More importantly, every behaviour recorded in protocol/usb-ptp/ was observed *through*
this CLI, so a CLI backend can be checked against four days of recorded camera output,
and a bindings backend could not.

The known cost of that choice is stated rather than discovered: **no gphoto2 route can
put the DRIVE question to the camera** (F021). That needs a raw-PTP client issuing
0x1016 with a data-OUT phase. This backend will honestly report REFUSED_BY_HOST for it.

Three invariants this module exists to hold:

1. **Never call `gphoto2` directly.** Always `tools/bin/xt1-gphoto2`, which pins the
   USB port, releases the camera from gvfs, and takes the exclusive lock. Bare gphoto2
   will send a session to a mounted USB stick with a DCIM folder and answer *"This
   camera does not provide any configuration options"* (D047).

2. **A write and its read-back share one invocation.** A PTP session does not outlive
   the process (D008), and the host-takes-control handover is applied and reversed
   inside a single libgphoto2 capture call. Reading back in a second process reads a
   different session — and on this body the value does not survive a session boundary
   at all: an ISO written in one session reads back as the camera's own value in the
   next (F005). Two processes would make every write look like a MISMATCH.

3. **Ordering within that invocation is set-then-get.** D027: the observation must
   postdate the perturbation. The retracted Auto-ISO verdict of 2026-11-05 put the
   read in the same command as the write and the whole test completed in one second,
   so "the value did not move" was equally consistent with three different causes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from typing import List, Optional, Sequence

from .backend import CameraBackend
from .classify import classify_write
from .log import CommandLog
from .outcomes import CameraState, Outcome, PropertyValue, WriteResult
from .parse import (
    index_by_path,
    parse_config_blocks,
    parse_config_entries,
    parse_config_paths,
    parse_int,
)
from .properties import STATE_PROPERTIES, PropertySpec, SHUTTER_COUNT

#: Default per-invocation ceiling. Generous because this body is slow to answer and
#: stingy because a hung gphoto2 holds the exclusive lock for everyone else.
DEFAULT_TIMEOUT = 90

#: Where tools/bin lives relative to this file: host/python/xt1bridge -> repo root.
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
_WRAPPER = os.path.join(_REPO_ROOT, "tools", "bin", "xt1-gphoto2")

USB_VENDOR_ID = "04cb"


def camera_on_bus() -> bool:
    """
    Whether a Fujifilm device is enumerated right now.

    Presence only. This says nothing about whether the body will answer PTP, accept a
    write or fire its shutter — it is the cheapest possible precondition, used to turn
    "the camera is absent" into `INVALID` before an invocation rather than after
    (D045, D058).
    """
    lsusb = shutil.which("lsusb")
    if lsusb is None:
        return False
    try:
        out = subprocess.run(
            [lsusb], capture_output=True, text=True, timeout=10
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return False
    return f"ID {USB_VENDOR_ID}:" in out


class GPhoto2CliBackend(CameraBackend):
    """
    USB PTP over the gphoto2 CLI.

    `connect()` does not open a long-lived session, because there is no such thing
    here: each invocation is its own PTP session. What it does is establish that the
    camera is reachable and record the tether profile, so that later results are
    admissible. Call it, but do not rely on it to keep anything open.
    """

    name = "usb-ptp (gphoto2 cli)"

    def __init__(
        self,
        *,
        wrapper: str = _WRAPPER,
        timeout: int = DEFAULT_TIMEOUT,
        log: Optional[CommandLog] = None,
    ) -> None:
        self.wrapper = wrapper
        self.timeout = timeout
        self.log = log if log is not None else CommandLog.disabled()
        self._connected = False
        self._profile_size = 0

    # --- invocation -------------------------------------------------------------

    def _run(self, args: Sequence[str], *, label: str) -> subprocess.CompletedProcess:
        """
        One wrapper invocation. stdout and stderr are combined.

        They are combined because gphoto2 splits values onto stdout and errors onto
        stderr, and a classifier that reads only one of the two can see a value with
        no error, or an error with no value, and be confident about either.
        """
        cmd = [self.wrapper, *args]
        started = time.time()

        if not os.access(self.wrapper, os.X_OK):
            # Synthesised rather than raised, so it flows through the same
            # classification path as any other failure and lands as INVALID. A
            # missing wrapper is exactly the condition that produced a retracted
            # verdict on 2026-11-06 (D044).
            proc = subprocess.CompletedProcess(
                cmd, 127, f"{self.wrapper}: command not found", ""
            )
        else:
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    stdin=subprocess.DEVNULL,
                )
                proc = subprocess.CompletedProcess(
                    cmd, proc.returncode, (proc.stdout or "") + (proc.stderr or ""), ""
                )
            except subprocess.TimeoutExpired as exc:
                captured = ""
                for stream in (exc.stdout, exc.stderr):
                    if stream:
                        captured += (
                            stream.decode(errors="replace")
                            if isinstance(stream, bytes)
                            else stream
                        )
                # 124 is GNU timeout's convention; reusing it keeps one meaning for
                # "did not complete" across the shell scripts and this backend.
                proc = subprocess.CompletedProcess(cmd, 124, captured, "")
            except OSError as exc:
                proc = subprocess.CompletedProcess(cmd, 127, f"{exc}", "")

        self.log.record(
            label=label,
            argv=cmd,
            exit_code=proc.returncode,
            output=proc.stdout,
            duration=time.time() - started,
        )
        return proc

    # --- connection -------------------------------------------------------------

    def connect(self) -> bool:
        if not camera_on_bus():
            self._connected = False
            self._profile_size = 0
            return False

        proc = self._run(["--list-config"], label="connect:list-config")
        paths = parse_config_paths(proc.stdout)
        self._profile_size = len(paths)
        self._connected = bool(paths)
        return self._connected

    def disconnect(self) -> None:
        # Nothing to close: each invocation is its own session. The method exists to
        # satisfy the interface and to be the place a future long-session backend
        # puts its teardown.
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    # --- reads ------------------------------------------------------------------

    def get_property(self, spec: PropertySpec) -> Optional[PropertyValue]:
        proc = self._run(
            ["--get-config", spec.key], label=f"get:{spec.key}"
        )
        entries = parse_config_entries(proc.stdout)
        if not entries:
            return None
        # A targeted --get-config returns exactly one block and prints no path line.
        if len(entries) == 1:
            return entries[0]
        by_path = index_by_path(proc.stdout)
        if spec.key in by_path:
            return by_path[spec.key]
        by_label = parse_config_blocks(proc.stdout)
        return by_label.get(spec.label)

    def enumerate_property(self, spec: PropertySpec) -> Sequence[str]:
        value = self.get_property(spec)
        return tuple(value.choices) if value else ()

    def get_camera_state(self) -> Optional[CameraState]:
        """
        Read the tether profile and the state properties.

        The profile listing comes first and on its own, because its *size* is the
        only trustworthy indicator of PC CONNECTION MODE (D050) and a snapshot
        without it is not admissible evidence later.
        """
        if not camera_on_bus():
            return None

        listing = self._run(["--list-config"], label="state:list-config")
        paths = parse_config_paths(listing.stdout)
        if not paths:
            return None

        args: List[str] = []
        for spec in STATE_PROPERTIES:
            args += ["--get-config", spec.key]
        probe = self._run(args, label="state:get-config")

        by_path = index_by_path(probe.stdout)
        by_label = parse_config_blocks(probe.stdout)

        properties = {}
        for spec in STATE_PROPERTIES:
            value = by_path.get(spec.key) or by_label.get(spec.label)
            if value is not None:
                properties[spec.key] = value

        count = properties.get(SHUTTER_COUNT.key)
        return CameraState(
            properties=properties,
            tether_profile_size=len(paths),
            shutter_count=parse_int(count.current) if count else None,
            read_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        )

    # --- writes -----------------------------------------------------------------

    def set_property(self, spec: PropertySpec, value: str) -> WriteResult:
        """
        Write, read back in the same invocation, and classify. Never raises.

        The barred check comes before anything else runs, mirroring
        tools/ff80-guard.sh: the allowlist is checked *before* the tool starts, so a
        mistake cannot reach the camera at all rather than being caught afterwards.
        """
        value = str(value)

        if spec.is_barred:
            result = WriteResult(
                prop=spec.key,
                requested=value,
                outcome=Outcome.BARRED,
                detail=spec.barred_reason or "",
            )
            self.log.record_decision(f"REFUSED (barred): {result}")
            return result

        if not camera_on_bus():
            result = WriteResult(
                prop=spec.key,
                requested=value,
                outcome=Outcome.INVALID,
                detail=(
                    "no Fujifilm device on the USB bus; nothing was sent and nothing "
                    "is known about the camera's value"
                ),
            )
            self.log.record_decision(f"NOT ATTEMPTED: {result}")
            return result

        # Set then get, in that order, in one process. See the module docstring —
        # all three of those properties are load-bearing.
        proc = self._run(
            [
                "--set-config",
                f"{spec.key}={value}",
                "--get-config",
                spec.key,
            ],
            label=f"set:{spec.key}={value}",
        )

        result = classify_write(
            spec,
            value,
            proc.returncode,
            proc.stdout,
            log_path=self.log.path,
        )
        self.log.record_decision(str(result))
        return result

    def set_property_ui(self, spec: PropertySpec, ui_value: int) -> WriteResult:
        """
        Write from a recipe's *displayed* value, converting to the wire scale.

        Refuses for any property whose mapping is not established — currently only
        NoiseReduction. See properties.to_wire; the refusal is the point.
        """
        from .properties import to_wire

        try:
            wire = to_wire(spec, ui_value)
        except ValueError as exc:
            result = WriteResult(
                prop=spec.key,
                requested=str(ui_value),
                outcome=Outcome.BARRED,
                detail=str(exc),
            )
            self.log.record_decision(f"REFUSED (no known scale): {result}")
            return result
        return self.set_property(spec, str(wire))
