#!/usr/bin/env python3
"""Speak PTP to the X-T1 directly, bypassing libgphoto2's host-side value check.

    tools/xt1-ptp.py probe                     READ-ONLY. identity + the camera's own
                                               property list + descriptors. Writes
                                               nothing. Safe in any connection mode.
    tools/xt1-ptp.py desc 0xd201               READ-ONLY. one property descriptor.
    tools/xt1-ptp.py ask-drive --value 1       THE EXPERIMENT. sends one
                                               SetDevicePropValue for 0xD201.
    tools/xt1-ptp.py ask-drive --sweep         asks for every plausible release mode,
                                               one at a time, restoring as it goes.
    tools/xt1-ptp.py terminate-capture --txn N sends TerminateOpenCapture (0x1018) for one
                                               open-capture transaction id. Built for F043:
                                               the freeze looks like an unfinished capture.
    tools/xt1-ptp.py handback --dry-run        READ-ONLY. what 0xD207 offers right now.
    tools/xt1-ptp.py handback --value N        write 0xD207 (authority handover), for F043's
                                               second candidate: hand the body back and see
                                               whether it will take another photograph.
    tools/xt1-ptp.py capture --times 2         fire 0x100E InitiateCapture and write NOTHING.
                                               Built for F045: libgphoto2 puts a 0xD207 write
                                               in front of every capture it makes, so asking
                                               whether the capture or the write is the cause
                                               needs a capture with no write in front of it.

WHY THIS TOOL EXISTS
--------------------

F020: the ten `capturemode` write attempts recorded as "the camera refused" never
reached the camera. libgphoto2 compares the requested value against its own enumeration
and returns without emitting anything. The camera's own descriptor for 0xD201 — real
bytes, 2026-11-06 — says UINT16, READ-WRITE, current 4, enumerating exactly one value: 4.
So every value except 4 is vetoed by the host before the wire.

F021 closed the two cheap ways around that. This is the expensive way, and it is the only
remaining route to an honest answer on objective #2.

RUN IT WITH THE RIGHT INTERPRETER

    /home/thegodworm/.local/xt1-tools/venv-fffw/bin/python3 tools/xt1-ptp.py probe

libusb1 is installed there (D001's no-sudo staging pattern). This script re-execs itself
into that interpreter automatically if the one you used cannot import usb1, so the line
above is a fallback rather than a requirement.

WHAT IT CAN AND CANNOT TOUCH

Writes are allowlisted in xt1bridge/ptp_usb.py: 0xD201 (DRIVE), 0x500F (ISO, the control
case) and 0xD207 (authority handover). Nothing else. FormatStore, ResetDevice and SelfTest
are explicitly barred with reasons. Firmware and calibration are not reachable from this
USB personality at all — those live behind the jig protocol and ff80-guard.sh.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import time

VENV_PYTHON = "/home/thegodworm/.local/xt1-tools/venv-fffw/bin/python3"

# Re-exec into the interpreter that has libusb1, once, before importing anything that
# needs it. D034/D044's lesson: a tool that fails with an import error the operator has
# to diagnose is a tool that costs a round trip. Guarded by an env var so a broken venv
# cannot produce an exec loop.
if "usb1" not in sys.modules:
    try:
        import usb1  # noqa: F401
    except ImportError:
        if not os.environ.get("XT1_PTP_REEXEC") and os.path.exists(VENV_PYTHON):
            os.environ["XT1_PTP_REEXEC"] = "1"
            os.execv(VENV_PYTHON, [VENV_PYTHON, os.path.abspath(__file__), *sys.argv[1:]])

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "host" / "python"))

from xt1bridge import ptp                      # noqa: E402
from xt1bridge.ptp_usb import (                # noqa: E402
    HostRefusal, PTPDevice, PTPTransportError,
)

# Candidate release-mode values. libgphoto2's Fuji table plus the neighbours, because
# the labels in that table are not trustworthy on this body: it reported value 4 as
# "Self-timer" while the camera's own Capture Delay read 0.000s (F015), and the owner
# reports the body landing in Toy Camera, an ADV position. So these are probed as RAW
# NUMBERS and reported as raw numbers. No label is asserted for a value this project
# has not watched take effect.
DRIVE_CANDIDATES = [1, 2, 3, 5, 6, 7, 8]


def stamp() -> str:
    return dt.datetime.now().strftime("%H:%M:%S")


def log_dir(name: str) -> pathlib.Path:
    d = REPO / "protocol" / "usb-ptp" / "logs" / (
        f"{name}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}")
    d.mkdir(parents=True, exist_ok=True)
    return d


def connection_mode_hint(info: ptp.DeviceInfo) -> str:
    """Infer the connection mode from what the camera advertises.

    Measured, not reported. F004 and the 2026-11-08 re-measurement: the MTP(PTP) storage
    profile advertises 4 device properties and no capture formats; PC SHOOT FIXED
    advertises 168 and does capture. D050 wants the mode recorded with every camera
    result, and the camera itself is a better witness for it than a menu the operator
    may not be able to reach.
    """
    n = len(info.device_properties)
    if n <= 8 and not info.capture_formats:
        return (f"MTP(PTP) storage profile — {n} properties, no capture formats.\n"
                "  0xD201 is NOT exposed in this mode. A DRIVE result is impossible here;\n"
                "  the camera must be in PC SHOOT FIXED or PC SHOOT AUTO.")
    if n > 100:
        return f"a PC SHOOT tethering profile — {n} properties advertised."
    return f"unrecognised profile — {n} properties, {len(info.capture_formats)} capture formats."


# ------------------------------------------------------------------------------- probe

def cmd_probe(args: argparse.Namespace) -> int:
    out = log_dir("exp-23-ptp-probe")
    print("=" * 66)
    print(" xt1-ptp probe — READ-ONLY. No property is written.")
    print(f" logs: {out}")
    print("=" * 66)

    record: dict = {"when": dt.datetime.now().isoformat(), "writes_attempted": 0}
    try:
        with PTPDevice(verbose=args.verbose) as dev:
            info, _ = dev.get_device_info()
            print(f"\n[{stamp()}] the camera's own DeviceInfo — not libgphoto2's:\n")
            print(info.describe())
            print(f"\nconnection mode (inferred from the camera): {connection_mode_hint(info)}")

            record["identity"] = {
                "manufacturer": info.manufacturer, "model": info.model,
                "firmware": info.device_version, "serial": info.serial_number,
                "n_operations": len(info.operations),
                "n_properties": len(info.device_properties),
                "properties": [f"0x{c:04x}" for c in info.device_properties],
                "capture_formats": [f"0x{c:04x}" for c in info.capture_formats],
            }

            print(f"\n[{stamp()}] properties the CAMERA lists ({len(info.device_properties)}):")
            for code in info.device_properties:
                print(f"  0x{code:04x}  {ptp.PROPERTY_NAMES.get(code, '')}")

            print(f"\n[{stamp()}] descriptors for the properties this project cares about:")
            record["descriptors"] = {}
            for code in (ptp.DPC_BATTERY_LEVEL, ptp.DPC_EXPOSURE_INDEX,
                         ptp.DPC_FUJI_RELEASE_MODE, ptp.DPC_FUJI_PRIORITY_MODE):
                listed = info.supports_property(code)
                desc, exchange = dev.get_prop_desc(code)
                print(f"\n  --- 0x{code:04x} {ptp.PROPERTY_NAMES.get(code, '')} "
                      f"(in the camera's list: {'yes' if listed else 'no'}) ---")
                if desc is None:
                    print(f"      camera answered {ptp.response_name(exchange.response_code or 0)}")
                    record["descriptors"][f"0x{code:04x}"] = {
                        "listed": listed,
                        "response": ptp.response_name(exchange.response_code or 0),
                    }
                    continue
                for line in desc.describe().splitlines():
                    print(f"      {line}")
                record["descriptors"][f"0x{code:04x}"] = {
                    "listed": listed, "datatype": desc.datatype_name,
                    "writable": desc.writable, "current": desc.current,
                    "form": desc.form_name, "enum": desc.enum,
                }

            (out / "transcript.txt").write_text("\n".join(dev.transcript) + "\n")
    except PTPTransportError as exc:
        print(f"\nTRANSPORT FAILED — {exc}")
        (out / "VERDICT.txt").write_text(
            f"INVALID — the transport failed, so nothing was measured about the camera.\n\n{exc}\n")
        return 4

    (out / "probe.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"\n[{stamp()}] probe complete. Nothing was written. logs: {out}")
    return 0


# -------------------------------------------------------------------------------- desc

def cmd_desc(args: argparse.Namespace) -> int:
    code = int(args.code, 0)
    try:
        with PTPDevice(verbose=args.verbose) as dev:
            desc, exchange = dev.get_prop_desc(code)
            if desc is None:
                print(f"camera answered {ptp.response_name(exchange.response_code or 0)} "
                      f"for 0x{code:04x}")
                return 3
            print(desc.describe())
    except PTPTransportError as exc:
        print(f"TRANSPORT FAILED — {exc}")
        return 4
    return 0


# --------------------------------------------------------------------------- ask-drive

def cmd_ask_drive(args: argparse.Namespace) -> int:
    """Ask the camera about DRIVE. One SetDevicePropValue per candidate value.

    The verdict distinguishes four outcomes, and the distinctions are the deliverable:

      ACCEPTED        camera answered OK and the read-back changed. Objective #2 has a
                      route. The read-back is required — F005's noise-reduction error
                      was a write that returned no error and landed on a different
                      value than requested.
      CAMERA-REFUSED  camera answered InvalidDevicePropValue / Format / AccessDenied.
                      This is the genuine negative the project has never had, and it
                      would make Disproved defensible for the first time.
      BUSY/OTHER      camera answered something that is not about the value. Says
                      nothing about DRIVE — DeviceBusy has appeared on this body for
                      every property including ones known writable (F015).
      INVALID         nothing was sent, or 0xD201 is not exposed in this mode.
    """
    if args.sweep:
        values = list(DRIVE_CANDIDATES)
    elif args.value is not None:
        values = [args.value]
    else:
        print("error: give --value N or --sweep", file=sys.stderr)
        return 2

    out = log_dir("exp-23-drive-direct")
    print("=" * 66)
    print(" xt1-ptp ask-drive — Experiment 23")
    print(" Sends SetDevicePropValue for 0xD201 with NO host-side value check.")
    print(f" values to ask about : {values}")
    print(f" logs                : {out}")
    print("=" * 66)
    print("\n This writes ONE shooting property. It triggers no release, touches no")
    print(" firmware and cannot reach calibration from this USB personality.\n")

    results: list[dict] = []
    verdict_lines: list[str] = []
    original: int | None = None

    try:
        with PTPDevice(verbose=args.verbose) as dev:
            info, _ = dev.get_device_info()
            mode = connection_mode_hint(info)
            print(f"[{stamp()}] camera says: {info.model} {info.device_version}")
            print(f"[{stamp()}] connection mode: {mode}\n")

            if not info.supports_property(ptp.DPC_FUJI_RELEASE_MODE):
                msg = (
                    "INVALID — 0xD201 is not in the camera's own property list, so there is\n"
                    "nothing to ask. This is NOT a DRIVE result.\n\n"
                    f"The camera advertises {len(info.device_properties)} properties:\n  {mode}\n\n"
                    "Set PC CONNECTION MODE to PC SHOOT FIXED and run this again.\n"
                )
                print(msg)
                (out / "VERDICT.txt").write_text(msg)
                (out / "transcript.txt").write_text("\n".join(dev.transcript) + "\n")
                return 3

            desc, _ = dev.get_prop_desc(ptp.DPC_FUJI_RELEASE_MODE)
            if desc is None:
                msg = "INVALID — 0xD201 is listed but its descriptor could not be read.\n"
                print(msg)
                (out / "VERDICT.txt").write_text(msg)
                return 3

            print("[%s] the camera's own descriptor, before anything is sent:" % stamp())
            for line in desc.describe().splitlines():
                print(f"    {line}")
            original = desc.current
            print(f"\n[{stamp()}] baseline value to restore to: {original!r}\n")
            (out / "00-descriptor-before.txt").write_text(desc.describe() + "\n")

            for value in values:
                if value == original:
                    print(f"[{stamp()}] 0x{value:04x} == the current value; skipping "
                          "(a no-op write proves nothing)")
                    continue
                in_enum = value in desc.enum
                note = ("in the enumeration" if in_enum
                        else "NOT in the enumeration — libgphoto2 would have stopped here")
                print(f"[{stamp()}] asking for {value}  ({note})")

                exchange = dev.set_prop_value(
                    ptp.DPC_FUJI_RELEASE_MODE, value, desc.datatype)
                after, _ = dev.get_prop_value(ptp.DPC_FUJI_RELEASE_MODE, desc.datatype)

                row = {
                    "requested": value, "in_libgphoto2_enum": in_enum,
                    "sent": exchange.sent,
                    "response": ptp.response_name(exchange.response_code or 0),
                    "response_code": exchange.response_code,
                    "read_back": after,
                }
                results.append(row)

                if not exchange.camera_answered:
                    outcome = "INVALID — nothing reached the camera"
                elif exchange.ok and after == value:
                    outcome = f"ACCEPTED — camera OK and read-back is {after!r}"
                elif exchange.ok and after != value:
                    # The F005 noise-reduction shape: no error, different value.
                    outcome = (f"MISMATCH — camera said OK but read back {after!r}, "
                               f"not {value!r}")
                elif exchange.camera_refused_value:
                    outcome = (f"CAMERA-REFUSED — {ptp.response_name(exchange.response_code)}. "
                               "The camera itself declined this value.")
                else:
                    outcome = (f"NOT-ABOUT-THE-VALUE — {ptp.response_name(exchange.response_code)}. "
                               "Says nothing about DRIVE.")
                row["outcome"] = outcome
                print(f"           -> {outcome}\n")
                verdict_lines.append(f"  {value:>3} : {outcome}")
                time.sleep(0.4)

            # Restore. A restore that does not verify itself is not a restore (D019).
            if original is not None and results:
                last = results[-1]["read_back"]
                if last != original:
                    print(f"[{stamp()}] restoring to {original!r}")
                    rex = dev.set_prop_value(
                        ptp.DPC_FUJI_RELEASE_MODE, original, desc.datatype)
                    back, _ = dev.get_prop_value(ptp.DPC_FUJI_RELEASE_MODE, desc.datatype)
                    ok = back == original
                    print(f"           restore {'VERIFIED' if ok else 'NOT VERIFIED'}: "
                          f"read back {back!r} "
                          f"({ptp.response_name(rex.response_code or 0)})")
                    (out / "99-restore.txt").write_text(
                        f"requested {original!r}\nread back {back!r}\n"
                        f"verified  {ok}\nresponse  "
                        f"{ptp.response_name(rex.response_code or 0)}\n")
                else:
                    print(f"[{stamp()}] value is already {original!r}; nothing to restore")

            (out / "transcript.txt").write_text("\n".join(dev.transcript) + "\n")
    except HostRefusal as exc:
        print(f"\nHOST REFUSED — {exc}")
        (out / "VERDICT.txt").write_text(
            f"HOST-REFUSED — this computer declined before sending. The camera was NOT\n"
            f"asked, so this is not a DRIVE result.\n\n{exc}\n")
        return 5
    except PTPTransportError as exc:
        print(f"\nTRANSPORT FAILED — {exc}")
        (out / "VERDICT.txt").write_text(
            f"INVALID — the transport failed, so nothing was measured.\n\n{exc}\n")
        return 4

    accepted = [r for r in results if r["outcome"].startswith("ACCEPTED")]
    refused = [r for r in results if r["outcome"].startswith("CAMERA-REFUSED")]
    summary = [
        "Experiment 23 — asking the camera about DRIVE directly",
        f"values asked about : {len(results)}",
        f"accepted           : {len(accepted)}",
        f"camera-refused     : {len(refused)}",
        "",
        *verdict_lines,
        "",
    ]
    if accepted:
        summary += [
            "VERDICT: the camera ACCEPTED at least one release mode it was asked for.",
            "Objective #2 has a route. Every accepted value still needs confirming by a",
            "frame taken at that setting — an accepted write and a honoured write are",
            "different claims (F005, F015).",
        ]
    elif refused and not accepted:
        summary += [
            "VERDICT: every value was refused BY THE CAMERA, with a value-specific code.",
            "This is the first genuine camera-side negative on DRIVE. F020's host-side",
            "veto is excluded here by construction: these writes went on the wire, and",
            "the transcript records the bytes.",
        ]
    else:
        summary += [
            "VERDICT: no value-specific answer was obtained. Nothing here supports or",
            "weakens objective #2. Read the per-value outcomes above for why.",
        ]
    text = "\n".join(summary) + "\n"
    print("\n" + text)
    (out / "VERDICT.txt").write_text(text)
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    return 0


# ------------------------------------------------------------------ terminate-capture

# 0x1018 TerminateOpenCapture. PTP pairs it with 0x101c InitiateOpenCapture and NOT with the
# one-shot 0x100e InitiateCapture -- a still capture has nothing to terminate. Defined here
# rather than in the codec because nothing else in this project sends it, and a constant in
# a shared module invites it being used casually.
OP_TERMINATE_OPEN_CAPTURE = 0x1018


def cmd_terminate_capture(args: argparse.Namespace) -> int:
    """Send exactly one TerminateOpenCapture. No property is written and nothing is captured.

    The parameter is the TransactionID of the 0x101c that opened the capture. libgphoto2 does
    not print that id in its debug log, so a caller reading a trace cannot know it -- hence
    --txn. A wrong id is a camera-side rejection that changes nothing, which is why sweeping
    a few is safe; every response is reported rather than only the last.
    """
    out = log_dir("exp-34-terminate")
    print("=" * 66)
    print(" xt1-ptp terminate-capture — send 0x1018 TerminateOpenCapture")
    print(f" transaction id      : {args.txn}")
    print(f" logs                : {out}")
    print("=" * 66)
    print("\n This closes an OPEN capture. It writes no property and takes no photograph.\n")

    try:
        with PTPDevice(verbose=args.verbose) as dev:
            exchange = dev.transact(OP_TERMINATE_OPEN_CAPTURE, [args.txn], expect_data=False)
            line = (f"txn {args.txn}: {exchange.describe()}"
                    if exchange.camera_answered
                    else f"txn {args.txn}: NOT ANSWERED — {exchange.note or 'no response'}")
            print(" " + line)
            (out / f"terminate-txn-{args.txn}.txt").write_text(
                line + "\n\n" + "\n".join(dev.transcript) + "\n")
            if not exchange.camera_answered:
                return 4
            if exchange.ok:
                print("\n ACCEPTED — the body closed an open capture. Whether that was the "
                      "capture\n this project left behind is a separate question; the retry "
                      "answers it.")
                return 0
            print(f"\n camera answered {ptp.response_name(exchange.response_code)}. "
                  "Nothing changed.")
            return 3
    except HostRefusal as exc:
        print(f"\n HOST REFUSAL — {exc}")
        return 5
    except PTPTransportError as exc:
        print(f"\n TRANSPORT FAILED — {exc}")
        return 4


# --------------------------------------------------------------------------- capture

# 0x100E InitiateCapture. It is on the camera's own advertised operation list (F004) and is the
# operation libgphoto2 sends for a still. What is unusual here is everything that is NOT sent
# with it: no SetDevicePropValue before or after, and no attempt to fetch the object. F044 §6
# leaves 0xD207 as the one reading that separates a healthy body (1) from a stuck one (2), and
# libgphoto2 writes 2 at session open -- so every capture this project has made so far had that
# write in front of it. This is the only way to ask which of the two the freeze belongs to.
OP_INITIATE_CAPTURE = 0x100E


def cmd_capture(args: argparse.Namespace) -> int:
    """Fire the shutter without writing a property. The object is left on the camera."""
    out = log_dir("exp-37-raw-capture")
    code = ptp.DPC_FUJI_PRIORITY_MODE
    print("=" * 66)
    print(" xt1-ptp capture — InitiateCapture, no property written")
    print(f" attempts            : {args.times}, gap {args.gap:g}s")
    print(f" storage / format    : 0x{args.storage:08x} / 0x{args.format:08x}")
    print(f" logs                : {out}")
    print("=" * 66)
    print("\n 0x100E only. Nothing is downloaded and no value is set, so a capture here cannot\n"
          " be blamed on a write this tool made.\n")

    try:
        with PTPDevice(verbose=args.verbose) as dev:
            desc, _ = dev.get_prop_desc(code)
            before = desc.current if desc else None
            print(f"before: {before!r}")
            rows: list[str] = []
            refused = 0
            for i in range(1, args.times + 1):
                t0 = time.monotonic()
                exchange = dev.transact(OP_INITIATE_CAPTURE,
                                        [args.storage, args.format], expect_data=False)
                ms = (time.monotonic() - t0) * 1000
                if exchange.ok:
                    print(f"capture {i}: ok 0x{exchange.response_code:04x} ({ms:.0f} ms)")
                    rows.append(f"capture {i}: ok 0x{exchange.response_code:04x} ({ms:.0f} ms)")
                elif exchange.camera_answered:
                    refused += 1
                    print(f"capture {i}: refused 0x{exchange.response_code:04x} "
                          f"{ptp.response_name(exchange.response_code)} ({ms:.0f} ms)")
                    rows.append(f"capture {i}: refused 0x{exchange.response_code:04x} "
                                f"{ptp.response_name(exchange.response_code)} ({ms:.0f} ms)")
                else:
                    print(f"capture {i}: NOT ANSWERED — {exchange.note or 'no response'}")
                    rows.append(f"capture {i}: not answered")
                if i < args.times:
                    time.sleep(args.gap)

            desc2, _ = dev.get_prop_desc(code)
            after = desc2.current if desc2 else None
            print(f"after: {after!r}")
            (out / "capture.txt").write_text(
                "\n".join([f"before: {before!r}", *rows, f"after: {after!r}", "",
                           *dev.transcript]) + "\n")
            return 3 if refused else 0
    except HostRefusal as exc:
        print(f"\n HOST REFUSAL — {exc}")
        return 5
    except PTPTransportError as exc:
        print(f"\n TRANSPORT FAILED — {exc}")
        return 4


# ------------------------------------------------------------------------- handback

def cmd_handback(args: argparse.Namespace) -> int:
    """Read, and optionally write, 0xD207 -- the camera/USB authority handover.

    F043 §9's second candidate: the body may be stuck because authority was handed to this
    host and never handed back. 0xD207 is already on the write allowlist (it is the property
    libgphoto2 itself sets at session open and close), so this adds no new reach -- only a
    way to point at it deliberately, with the camera's own enumeration as the boundary.

    --dry-run sends nothing and prints what the camera offers. A value outside the camera's
    own enumeration is refused HERE, by this host, and never reported as a camera answer.
    """
    out = log_dir("exp-35-handback")
    code = ptp.DPC_FUJI_PRIORITY_MODE
    try:
        with PTPDevice(verbose=args.verbose) as dev:
            desc, exchange = dev.get_prop_desc(code)
            if desc is None:
                print(f"camera answered {ptp.response_name(exchange.response_code or 0)} "
                      f"for 0x{code:04x} — nothing to read")
                (out / "handback.txt").write_text(
                    f"0x{code:04x} descriptor refused: {exchange.describe()}\n")
                return 3

            enum = list(desc.enum or [])
            # Machine-readable lines first: exp-35 parses these, and a parsed claim is
            # harder to misread than a sentence.
            print(f"current: {desc.current}")
            print("enum: " + " ".join(str(v) for v in enum))
            print()
            for line in desc.describe().splitlines():
                print("  " + line)
            (out / "handback.txt").write_text(desc.describe() + "\n")

            if args.dry_run:
                print("\n dry run — nothing was sent.")
                return 0
            if args.value is None:
                print("error: give --value N, or --dry-run to look", file=sys.stderr)
                return 2
            if enum and args.value not in enum:
                print(f"\n REFUSED BY THIS HOST: {args.value} is not in the camera's own "
                      f"enumeration {enum}. Nothing was sent.")
                return 5

            print(f"\n writing 0xD207 <- {args.value!r}")
            exchange = dev.set_prop_value(code, args.value, desc.datatype)
            after, _ = dev.get_prop_value(code, desc.datatype)
            print(" " + exchange.describe())
            print(f" read back: {after!r}")
            if not exchange.camera_answered:
                return 4
            if exchange.ok and after == args.value:
                print("\n ACCEPTED — the handover value changed. Whether the body now takes "
                      "another\n photograph is a separate question; the experiment answers it.")
                return 0
            if exchange.ok:
                print("\n MISMATCH — no error, but the value is not the one asked for.")
                return 3
            print(f"\n camera answered {ptp.response_name(exchange.response_code)}. "
                  "The write did not take.")
            return 3
    except HostRefusal as exc:
        print(f"\n HOST REFUSAL — {exc}")
        return 5
    except PTPTransportError as exc:
        print(f"\n TRANSPORT FAILED — {exc}")
        return 4


def cmd_events(args: argparse.Namespace) -> int:
    """READ-ONLY: capture PTP events and property changes during a control actuation.

    WHAT IT CAN SEE, AND WHAT IT CANNOT (be honest in the log):
    - CAN: PTP events the camera pushes on its interrupt endpoint (DevicePropChanged,
      CaptureComplete, vendor 0xC1xx), and any of its ~168 properties whose value moves.
    - CANNOT: the firmware's internal UI key code (the 0x89-namespace the drive controller
      0x01aed690 switches on, F070). That lives in RAM at 0x018bb99c and no USB channel
      exposes it — 0xD212 FUJI_CurrentState answers 0x201b (MENU-ROUTE-CHECK.md). So a
      control that only navigates menus may surface NOTHING here, and that silence is a
      real datum, not a failure.

    Writes nothing, triggers no release. It only reads DeviceInfo, property descriptors and
    the interrupt endpoint.
    """
    out = log_dir("exp-38-control-events")
    print("=" * 66)
    print(" xt1-ptp events — READ-ONLY. No property is written, no release sent.")
    print(f" control under test: {args.control}")
    print(f" logs: {out}")
    print("=" * 66)

    record: dict = {"when": dt.datetime.now().isoformat(), "control": args.control,
                    "writes_attempted": 0, "events": []}
    try:
        with PTPDevice(verbose=args.verbose) as dev:
            info, _ = dev.get_device_info()
            print(f"\n[{stamp()}] camera: {info.model} {info.device_version}, "
                  f"{len(info.device_properties)} properties "
                  f"({connection_mode_hint(info)})")
            if len(info.device_properties) < 100:
                print("  ⚠ fewer than 100 properties — this is NOT PC SHOOT FIXED. The "
                      "drive surface is only present in FIXED; set the mode and retry.")
            if not dev.has_event_endpoint():
                print("  ⚠ no interrupt endpoint found — event capture unavailable on this "
                      "interface; only the property diff will run.")

            skipped: set[int] = set()

            def snapshot() -> dict:
                # A single property with a descriptor this codec cannot parse (some vendor
                # forms) must not abort the whole probe — skip it and record which.
                snap = {}
                for code in info.device_properties:
                    try:
                        desc, _ = dev.get_prop_desc(code)
                    except Exception as exc:  # PTPCodecError among them
                        skipped.add(code)
                        continue
                    if desc is not None:
                        snap[code] = desc.current
                return snap

            before = {} if args.no_snapshot else snapshot()
            if before:
                print(f"[{stamp()}] baseline captured: {len(before)} property values"
                      + (f" ({len(skipped)} unparseable, skipped)" if skipped else ""))

            print(f"\n[{stamp()}] >>> ACTUATE '{args.control}' NOW — listening "
                  f"{args.seconds:.0f}s <<<\n")
            import time
            deadline = time.monotonic() + args.seconds
            n = 0
            while time.monotonic() < deadline:
                ev = dev.read_event(timeout_ms=500)
                if ev is None:
                    continue
                code, params = ev
                n += 1
                line = (f"[{stamp()}] EVENT 0x{code:04x} "
                        f"params={[hex(p) for p in params]}")
                print("  " + line)
                record["events"].append({"code": f"0x{code:04x}",
                                         "params": [hex(p) for p in params]})
            print(f"\n[{stamp()}] listening done — {n} event(s) captured")

            diff = {}
            if before:
                after = snapshot()
                for code in before:
                    if code in after and after[code] != before[code]:
                        diff[code] = (before[code], after[code])
                if diff:
                    print(f"[{stamp()}] property changes during the window:")
                    for code, (b, a) in diff.items():
                        name = ptp.PROPERTY_NAMES.get(code, "")
                        print(f"   0x{code:04x} {name}: {b} -> {a}")
                else:
                    print(f"[{stamp()}] no property changed (the control is not "
                          "PTP-property-visible)")
            record["property_changes"] = {
                f"0x{c:04x}": [b, a] for c, (b, a) in diff.items()}
            record["n_events"] = n
            (out / "transcript.txt").write_text("\n".join(dev.transcript) + "\n")
    except PTPTransportError as exc:
        print(f"\nTRANSPORT FAILED — {exc}")
        (out / "VERDICT.txt").write_text(
            f"INVALID — transport failed, nothing measured.\n\n{exc}\n")
        return 4

    (out / "events.json").write_text(json.dumps(record, indent=2) + "\n")
    verdict = ("SIGNAL" if (record["n_events"] or record.get("property_changes"))
               else "SILENT")
    (out / "VERDICT.txt").write_text(
        f"{verdict} — control '{args.control}': "
        f"{record['n_events']} event(s), "
        f"{len(record.get('property_changes', {}))} property change(s).\n"
        "SILENT means no host-visible signal; the internal UI code is not readable here "
        "(see the function docstring and F070/F071).\n")
    print(f"\n[{stamp()}] {verdict}. Nothing was written. logs: {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="print every PTP exchange as it happens")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("probe", help="READ-ONLY identity, property list and descriptors")

    d = sub.add_parser("desc", help="READ-ONLY one property descriptor")
    d.add_argument("code", help="property code, e.g. 0xd201")

    a = sub.add_parser("ask-drive", help="send SetDevicePropValue for 0xD201")
    a.add_argument("--value", type=int, help="one release-mode value to ask about")
    a.add_argument("--sweep", action="store_true",
                   help=f"ask about each of {DRIVE_CANDIDATES} in turn")

    t = sub.add_parser("terminate-capture",
                       help="send TerminateOpenCapture (0x1018) for one transaction id")
    t.add_argument("--txn", type=int, required=True,
                   help="transaction id of the open capture (libgphoto2 does not print it)")

    c = sub.add_parser("capture",
                       help="InitiateCapture (0x100E) with no property written at all")
    c.add_argument("--times", type=int, default=2, help="how many releases to ask for")
    c.add_argument("--gap", type=float, default=3.0, help="seconds between releases")
    c.add_argument("--storage", type=lambda v: int(v, 0), default=0xFFFFFFFF,
                   help="StorageID parameter (default 0xFFFFFFFF, as libgphoto2 sends)")
    c.add_argument("--format", type=lambda v: int(v, 0), default=0,
                   help="ObjectFormatCode parameter (default 0 = unspecified)")

    h = sub.add_parser("handback", help="read or write 0xD207, the authority handover")
    h.add_argument("--value", type=int, help="value to write; must be in the camera's enum")
    h.add_argument("--dry-run", action="store_true", help="read only, send nothing")

    ev = sub.add_parser("events",
                        help="READ-ONLY: capture PTP events + property changes while a "
                             "control is actuated")
    ev.add_argument("--seconds", type=float, default=20.0,
                    help="how long to listen on the event endpoint")
    ev.add_argument("--control", default="(unnamed)",
                    help="name of the control the owner will actuate, for the log")
    ev.add_argument("--no-snapshot", action="store_true",
                    help="skip the before/after full-property diff (events only)")

    args = parser.parse_args(argv)
    if args.command == "probe":
        return cmd_probe(args)
    if args.command == "desc":
        return cmd_desc(args)
    if args.command == "ask-drive":
        return cmd_ask_drive(args)
    if args.command == "terminate-capture":
        return cmd_terminate_capture(args)
    if args.command == "capture":
        return cmd_capture(args)
    if args.command == "handback":
        return cmd_handback(args)
    if args.command == "events":
        return cmd_events(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
