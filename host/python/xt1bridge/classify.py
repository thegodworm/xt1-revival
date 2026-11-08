"""
The write classifier.

A **pure function**: (spec, requested, exit code, output text) -> WriteResult. No
subprocess, no camera, no clock. That is the single most important design decision in
this package, because it means the rule that cost this project three retracted verdicts
can be tested against the camera's own recorded words while the camera is in pieces on
a desk.

host/python/tests/test_classify.py feeds real logs from protocol/usb-ptp/logs/ through
this function and asserts the outcome. Every assertion there is a case that was
previously decided by hand, and two of them were decided *wrongly* by hand at the time.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from .outcomes import Outcome, PropertyValue, WriteResult
from .parse import ErrorKind, GPhotoError, parse_config_entries, parse_errors
from .properties import PropertySpec

#: Exit codes that mean the invocation never transacted with the camera. From
#: tools/bin/xt1-gphoto2 and the shell/coreutils conventions it relies on.
INVALID_EXIT_CODES: Dict[int, str] = {
    75: "camera lock busy — another process holds the X-T1 (D024)",
    76: "no Fujifilm device (04cb) on the USB bus; the wrapper refused to run (D047)",
    124: "timed out before completing (GNU timeout)",
    126: "wrapper found but not executable",
    127: (
        "command not found — the wrapper was not on PATH. This exact condition "
        "produced a retracted 'STILL INHIBITED' verdict on 2026-11-06 (D044, D045)"
    ),
}

#: Substrings that mean the same thing when the exit code is unhelpful. The French
#: forms are here because this host runs a French locale and the English ones will not
#: appear: `install` reported "Aucun fichier ou dossier de ce nom" on 2026-11-05 and it
#: read exactly like "the file was never created".
_INVALID_MARKERS = (
    "no Fujifilm device",
    "camera lock busy",
    "command not found",
    "No such file or directory",
    "Aucun fichier ou dossier",
    "commande introuvable",
)


def _normalise(value: Optional[str]) -> Optional[str]:
    return value.strip() if value is not None else None


def _values_agree(requested: str, observed: Optional[str]) -> bool:
    """
    Whether the camera's read-back is the value we asked for.

    String comparison first, then an integer comparison for the cases where the two
    sides differ only in formatting. Deliberately NOT a loose or fuzzy match: this
    predicate is the sole gate on `Outcome.CONFIRMED`, and anything it waves through
    becomes a false success.
    """
    if observed is None:
        return False
    a, b = requested.strip(), observed.strip()
    if a == b:
        return True
    try:
        return int(a) == int(b)
    except ValueError:
        return False


def _find_readback(
    entries: List[PropertyValue], spec: PropertySpec
) -> Optional[PropertyValue]:
    """
    Locate the block that reports this property, or return None.

    Tried in order of reliability:

    1. the ``/main/...`` path, when the output carried path lines — unambiguous;
    2. the printed label — ambiguous in a full dump, so **last** occurrence wins,
       since that is the read that postdates the write (D027);
    3. if exactly one block came back at all, it is this property's — a targeted
       ``--get-config <key>`` returns exactly one block and does not print its path.

    Returning None is a normal, informative result: it becomes `UNVERIFIED`, never a
    success and never a refusal.
    """
    for entry in reversed(entries):
        if entry.path is not None and entry.path == spec.key:
            return entry

    matches = [e for e in entries if e.label.casefold() == spec.label.casefold()]
    if matches:
        return matches[-1]

    if len(entries) == 1:
        return entries[0]

    return None


def _errors_about(
    errors: Iterable[GPhotoError], spec: PropertySpec, requested: str
) -> List[GPhotoError]:
    """
    Filter errors down to the ones about this property.

    This is where the 2026-11-05 11:22:48 session would have been got right. One
    invocation wrote `prioritymode` and `iso`; `prioritymode` was refused with 0x2019
    and `iso` landed, read back as 320 from a camera that had been at 6400 (F007). A
    classifier asking "were there any errors?" calls that whole session a failure —
    which is what was reported to the owner, and had to be corrected.

    The host-side abort is matched on its *value* rather than on a property
    identifier, because that is all the line carries: ``failed to find value Single in
    list`` (F020). A value match is weaker evidence than a PTP code, so it is only
    accepted when the value is the one we requested.
    """
    out: List[GPhotoError] = []
    for err in errors:
        if err.kind is ErrorKind.HOST_ABORTED:
            if err.value is not None and _values_agree(requested, err.value):
                out.append(err)
            continue
        if err.concerns(key=spec.key, label=spec.label, ptp_code=spec.ptp_code):
            out.append(err)
    return out


def classify_write(
    spec: PropertySpec,
    requested: str,
    exit_code: int,
    output: str,
    *,
    log_path: Optional[str] = None,
) -> WriteResult:
    """
    Decide what happened to one write. See outcomes.Outcome for the taxonomy.

    `output` is combined stdout+stderr. They are combined on purpose: gphoto2 prints
    errors to stderr and values to stdout, and a classifier that reads only one of
    them can see a value with no error, or an error with no value, and be confident
    about either.
    """

    def result(outcome: Outcome, **kw) -> WriteResult:
        return WriteResult(
            prop=spec.key,
            requested=requested,
            outcome=outcome,
            log_path=log_path,
            **kw,
        )

    if spec.is_barred:
        return result(Outcome.BARRED, detail=spec.barred_reason or "")

    # --- 1. did the invocation reach the camera at all? (D045) ---------------------
    if exit_code in INVALID_EXIT_CODES:
        return result(Outcome.INVALID, detail=INVALID_EXIT_CODES[exit_code])

    for marker in _INVALID_MARKERS:
        if marker in output:
            return result(
                Outcome.INVALID,
                detail=f"invocation did not reach the camera: {marker!r} in output",
            )

    errors = parse_errors(output)
    entries = parse_config_entries(output)

    if any(e.kind is ErrorKind.WRONG_DEVICE for e in errors):
        # "This camera does not provide any configuration options." A USB mass-storage
        # device correctly reporting it has no settings. Read as a camera answer it is
        # indistinguishable from the MTP(PTP) storage profile, i.e. from "the owner
        # left the camera in the wrong menu mode" (D047).
        return result(
            Outcome.INVALID,
            detail=(
                "the responding device is not this camera — it reports no "
                "configuration options at all (D047)"
            ),
        )

    if exit_code != 0 and not errors and not entries:
        return result(
            Outcome.INVALID,
            detail=(
                f"exit {exit_code} with no recognisable camera output; nothing was "
                f"established"
            ),
        )

    mine = _errors_about(errors, spec, requested)
    readback = _find_readback(entries, spec)
    observed = _normalise(readback.current) if readback is not None else None

    # --- 2. which machine refused? (D049) -----------------------------------------
    camera_refusals = [e for e in mine if e.kind is ErrorKind.CAMERA_REFUSED]
    if camera_refusals:
        err = camera_refusals[-1]
        return result(
            Outcome.REFUSED_BY_CAMERA,
            observed=observed,
            ptp_code=err.response_code,
            detail=err.text,
        )

    host_aborts = [e for e in mine if e.kind is ErrorKind.HOST_ABORTED]
    if host_aborts:
        return result(
            Outcome.REFUSED_BY_HOST,
            observed=observed,
            detail=(
                f"libgphoto2 rejected the value against its own copy of the camera's "
                f"enumeration and never transacted — the camera was not asked "
                f"(F020): {host_aborts[-1].text}"
            ),
        )

    unattributed = [e for e in mine if e.kind is ErrorKind.SET_FAILED_UNATTRIBUTED]
    not_found = [e for e in mine if e.kind is ErrorKind.PROPERTY_NOT_FOUND]

    # --- 3. is there a read-back to compare against? (D019) -----------------------
    if readback is None or observed is None:
        if not_found:
            return result(
                Outcome.UNVERIFIED,
                detail=(
                    "the read-back could not be performed, so the value is unknown: "
                    f"{not_found[-1].text}"
                ),
            )
        if unattributed:
            return result(
                Outcome.UNATTRIBUTED,
                detail=(
                    "the write failed and no read-back arrived; gphoto2's message "
                    f"names neither machine (D049): {unattributed[-1].text}"
                ),
            )
        if readback is None:
            return result(
                Outcome.UNVERIFIED,
                detail=(
                    "no read-back block for this property in the output; nothing "
                    "contradicted the write and nothing confirmed it"
                ),
            )
        return result(
            Outcome.UNVERIFIED,
            detail=(
                "the camera answered '(null)' for this property — it has no value to "
                "report, so no comparison is possible"
            ),
        )

    # --- 4. does observed match requested? ----------------------------------------
    if _values_agree(requested, observed):
        if unattributed:
            # The camera is at the requested value and gphoto2 also complained. Report
            # the agreement, but do not hide the complaint: this is the shape of the
            # 2026-11-05 session where a write landed amid other failures.
            return result(
                Outcome.CONFIRMED,
                observed=observed,
                detail=(
                    "camera reads the requested value; gphoto2 also printed an "
                    f"unattributed failure, recorded here: {unattributed[-1].text}"
                ),
            )
        return result(Outcome.CONFIRMED, observed=observed)

    if unattributed:
        return result(
            Outcome.UNATTRIBUTED,
            observed=observed,
            detail=(
                "the value did not change and gphoto2's message names neither "
                f"machine (D049): {unattributed[-1].text}"
            ),
        )

    return result(
        Outcome.MISMATCH,
        observed=observed,
        detail=(
            "the write reported no error, and the camera is at a different value "
            "than was requested"
        ),
    )
