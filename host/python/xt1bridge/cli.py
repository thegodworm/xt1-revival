"""
Command line for the bridge: ``python3 -m xt1bridge <command>``.

Exit codes are meaningful, because the shell experiment scripts will call this and
D035 is about exactly what happens when a wrapper reports success unconditionally:

    0   the operation did what it said — for a write, the camera reads the requested
        value and nothing else counts
    2   the camera refused (it answered, with a PTP response code)
    3   this host refused, or declined to ask the camera
    4   nothing was established: the invocation never reached the camera, or no
        read-back arrived, or nobody can say which machine refused
    5   barred by a project decision; no attempt was made
    6   usage error

Note that 0 is reachable *only* from Outcome.CONFIRMED. There is deliberately no exit
code meaning "probably fine".
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Optional

from .backend import CameraBackend
from .gphoto2_cli import GPhoto2CliBackend, camera_on_bus
from .log import CommandLog
from .mock import MockBackend
from .outcomes import Outcome
from .properties import REGISTRY, STATE_PROPERTIES, spec_for

EXIT_OK = 0
EXIT_CAMERA_REFUSED = 2
EXIT_HOST_REFUSED = 3
EXIT_NOTHING_ESTABLISHED = 4
EXIT_BARRED = 5
EXIT_USAGE = 6

_EXIT_FOR = {
    Outcome.CONFIRMED: EXIT_OK,
    Outcome.REFUSED_BY_CAMERA: EXIT_CAMERA_REFUSED,
    Outcome.MISMATCH: EXIT_CAMERA_REFUSED,
    Outcome.REFUSED_BY_HOST: EXIT_HOST_REFUSED,
    Outcome.UNATTRIBUTED: EXIT_NOTHING_ESTABLISHED,
    Outcome.UNVERIFIED: EXIT_NOTHING_ESTABLISHED,
    Outcome.INVALID: EXIT_NOTHING_ESTABLISHED,
    Outcome.BARRED: EXIT_BARRED,
}

#: Printed on exit by every command that touched the camera (D053). The body has been
#: left in PC SHOOT FIXED since 2026-11-04, where a frame taken with no host attached
#: has nowhere to go; that is a candidate cause of the stuck release the owner
#: reported. Early-exit paths need this most, which is why it is in a finally block.
HANDBACK = (
    "\nWhen you are finished with the camera: set PC CONNECTION MODE back to\n"
    "MTP(PTP), not PC SHOOT FIXED. In FIXED a frame is saved only to the host and\n"
    "the body stays tethered across an unplug. MTP(PTP) also mounts the card, which\n"
    "restores photo review and delete — the two rear buttons that no longer work.\n"
    "(D053, docs/RECOVERY.md)"
)


def _backend(args) -> CameraBackend:
    if args.mock:
        return MockBackend()
    return GPhoto2CliBackend(
        log=CommandLog(args.log) if args.log else CommandLog.disabled(),
        timeout=args.timeout,
    )


def _require_live_surface(backend: CameraBackend) -> Optional[int]:
    """
    Refuse to proceed unless the camera's own answer shows the control surface open.

    Not politeness. A verdict taken in `MTP(PTP)` is inadmissible (D009): that mode
    offers four properties and none of them bear on control, so a write failure there
    is a property of the menu setting, not of the camera. Establishing the mode from
    the camera rather than from the operator's report is D050, and the operator's
    report has been accurate while the session was talking to a USB flash drive
    (D047).
    """
    state = backend.get_camera_state()
    if state is None:
        print("camera: NOT REACHABLE — nothing on the bus, or it will not answer.")
        print("  Nothing was attempted. See docs/RECOVERY.md step 0a (power).")
        return EXIT_NOTHING_ESTABLISHED
    if not state.control_surface_live:
        print(
            f"camera: reachable, but the control surface is NOT open — "
            f"{state.tether_profile} ({state.tether_profile_size} properties)."
        )
        print(
            "  Set PC CONNECTION MODE to PC SHOOT FIXED. Refusing to write: a result\n"
            "  from this mode would say nothing about the camera (D009)."
        )
        return EXIT_HOST_REFUSED
    return None


def cmd_status(args) -> int:
    backend = _backend(args)
    if not args.mock and not camera_on_bus():
        print("camera: NOT ON THE BUS (no 04cb device).")
        print("  Nothing was sent. This is presence only — see tools/xt1-bus-history.sh")
        print("  for whether the body has enumerated at all recently (D058).")
        return EXIT_NOTHING_ESTABLISHED

    backend.connect()
    state = backend.get_camera_state()
    if state is None:
        print("camera: reachable on the bus but would not answer a config listing.")
        return EXIT_NOTHING_ESTABLISHED

    print(f"transport : {backend.name}")
    print(f"mode      : {state.tether_profile}  ({state.tether_profile_size} properties)")
    print(f"surface   : {'OPEN' if state.control_surface_live else 'CLOSED — no verdict admissible (D009)'}")
    if state.serial:
        print(f"serial    : {state.serial}")
    if state.shutter_count is not None:
        print(f"shutter   : {state.shutter_count} actuations (the release witness, D042)")
    else:
        print("shutter   : UNREADABLE — any release claim must be INCONCLUSIVE (D042)")
    print()
    for spec in STATE_PROPERTIES:
        value = state.get(spec.key)
        if value is None:
            print(f"  {spec.name:<16} (no answer)")
            continue
        shown = value.current if value.answered else "(camera has no value)"
        extra = f"  [{len(value.choices)} accepted]" if value.choices else ""
        print(f"  {spec.name:<16} {shown}{extra}")
    return EXIT_OK


def cmd_get(args) -> int:
    spec = spec_for(args.key)
    backend = _backend(args)
    backend.connect()
    value = backend.get_property(spec)
    if value is None:
        print(f"{spec.key}: NO ANSWER — nothing established.")
        return EXIT_NOTHING_ESTABLISHED
    if not value.answered:
        print(f"{spec.key}: the camera reports no value for this property ('(null)').")
        return EXIT_NOTHING_ESTABLISHED
    print(f"{spec.key} = {value.current}")
    return EXIT_OK


def cmd_enum(args) -> int:
    spec = spec_for(args.key)
    backend = _backend(args)
    backend.connect()
    choices = backend.enumerate_property(spec)
    if not choices:
        print(f"{spec.key}: the camera enumerated nothing. Not a verdict — a RANGE or")
        print("  TEXT property has no choice list, and an unreachable camera has none")
        print("  either.")
        return EXIT_NOTHING_ESTABLISHED
    print(f"{spec.key} accepts {len(choices)} values, read live from the camera:")
    for choice in choices:
        print(f"  {choice}")
    print(
        "\nRead now, not cached: these enumerations change between sessions (D043).\n"
        "A single member means the body's current state, not an unreachable property."
    )
    return EXIT_OK


def cmd_set(args) -> int:
    spec = spec_for(args.key)
    backend = _backend(args)
    backend.connect()

    if not args.force_mode:
        refusal = _require_live_surface(backend)
        if refusal is not None:
            return refusal

    result = backend.set_property(spec, args.value)
    print(result)

    if result.outcome is Outcome.CONFIRMED:
        print("\nThe camera reads the requested value. This is the only outcome that")
        print("means the setting took effect.")
    elif result.outcome is Outcome.REFUSED_BY_HOST:
        print("\nThe camera was NOT asked — this machine declined to send it (D049).")
        print("So this says nothing about whether the camera would have accepted it.")
    elif result.outcome in (Outcome.UNVERIFIED, Outcome.UNATTRIBUTED, Outcome.INVALID):
        print("\nNothing was established. This is not a negative result; it is the")
        print("absence of one.")
    return _EXIT_FOR[result.outcome]


def cmd_props(args) -> int:
    print(f"{len(REGISTRY)} registered properties:\n")
    for key, spec in REGISTRY.items():
        flag = "BARRED" if spec.is_barred else spec.writable
        print(f"  {key:<20} 0x{spec.ptp_code:04x}  {spec.name:<18} {flag}")
    print(
        "\nWritability is the camera's own GetDevicePropDesc flag, verified in the EXIF\n"
        "of a frame where it says 'confirmed'. libgphoto2's config listing is NOT the\n"
        "authority: it appends 60 properties to every Fuji body unconditionally and\n"
        "this one rejects all 60 (D006)."
    )
    return EXIT_OK


def _print_issues(issues) -> bool:
    """Print validation issues; return True if any were errors."""
    from .recipe import Severity

    for issue in issues:
        print(f"  {issue}")
    return any(i.severity is Severity.ERROR for i in issues)


def cmd_recipe_list(args) -> int:
    from .recipe import library

    recipes = library(args.library)
    if not recipes:
        print(f"no recipes in {args.library}")
        return EXIT_OK
    print(f"{len(recipes)} recipe(s) in {args.library}:\n")
    for recipe in recipes:
        fields = ", ".join(recipe.fields_present) or "(no settings)"
        errors = [i for i in recipe.validate() if i.severity.value == "error"]
        flag = f"  ⚠ {len(errors)} error(s)" if errors else ""
        print(f"  {recipe.name}{flag}")
        print(f"    {os.path.basename(recipe.path or '?')} — {fields}")
    return EXIT_OK


def cmd_recipe_show(args) -> int:
    from .recipe import resolve

    recipe = resolve(args.recipe, args.library)
    print(recipe.dumps(), end="")
    issues = recipe.validate()
    if issues:
        print("\nvalidation:")
        _print_issues(issues)
    return EXIT_OK


def cmd_recipe_validate(args) -> int:
    from .recipe import resolve

    recipe = resolve(args.recipe, args.library)
    issues = recipe.validate()
    print(f"{recipe.name}: {len(recipe.fields_present)} setting(s)")
    if not issues:
        print("  valid against the schema.")
    elif _print_issues(issues):
        print(
            "\nThis checks the file only. Values are checked against the camera's own\n"
            "enumerations when applied — those are dynamic and cannot be validated\n"
            "from a list in this package (D043)."
        )
        return EXIT_HOST_REFUSED
    return EXIT_OK


def cmd_recipe_apply(args) -> int:
    from .recipe import RecipeOutcome, apply as apply_recipe, resolve

    recipe = resolve(args.recipe, args.library)
    backend = _backend(args)
    backend.connect()

    result = apply_recipe(recipe, backend, allow_partial=args.allow_partial)
    print(result)
    if result.issues:
        print("\nvalidation:")
        _print_issues(result.issues)
    if result.skipped:
        print("\nnot applicable:")
        for item in result.skipped:
            print(f"  {item.field.name} = {item.requested!r}: {item.blocked}")
    if result.results:
        print("\nper parameter:")
        for write in result.results:
            print(f"  {write}")

    if result.outcome is RecipeOutcome.ALL_CONFIRMED:
        print("\nEvery parameter reads back at the requested value. This is the only")
        print("outcome meaning the camera holds the recipe.")
    elif result.outcome is RecipeOutcome.PARTIAL:
        print("\n⚠ The camera is in a state matching NO recipe — not this one, and no")
        print("longer the one it held before. On this body a wrong look cannot be")
        print("noticed by reviewing a frame: the playback button does not work (F022).")
    return {
        RecipeOutcome.ALL_CONFIRMED: EXIT_OK,
        RecipeOutcome.PARTIAL: EXIT_CAMERA_REFUSED,
        RecipeOutcome.NONE_LANDED: EXIT_CAMERA_REFUSED,
        RecipeOutcome.NOT_ATTEMPTED: EXIT_HOST_REFUSED,
    }[result.outcome]


def cmd_recipe_capture(args) -> int:
    from .recipe import capture

    backend = _backend(args)
    backend.connect()
    recipe = capture(backend, name=args.name)
    if recipe is None:
        print("the camera answered none of the recipe properties — nothing captured.")
        print("  Not a verdict: an unreachable camera and a closed control surface")
        print("  both look like this. Check `status` first.")
        return EXIT_NOTHING_ESTABLISHED

    text = recipe.dumps()
    if args.out:
        recipe.save(args.out)
        print(f"wrote {args.out}")
    print(text, end="")
    if recipe.notes.startswith("INCOMPLETE") or "INCOMPLETE" in recipe.notes:
        print(
            "\n⚠ Incomplete — see 'notes'. The gap is recorded IN the file, because a\n"
            "recipe silently short of a parameter applies cleanly and produces a\n"
            "different photograph."
        )
    print(
        "\nThis is the only settings backup this body has: the X-T1 has no USB\n"
        "backup/restore connection mode — that arrived on later processors (F018)."
    )
    return EXIT_OK


def cmd_recipe_fields(args) -> int:
    from .recipe import SCHEMA, Kind

    print(f"{len(SCHEMA)} recipe fields, in application order:\n")
    for f in SCHEMA:
        scale = (
            f"×{f.spec.ui_scale}" if f.kind is Kind.UI_SCALED and f.spec.ui_scale
            else f.kind.value
        )
        print(f"  {f.name:<22} {f.spec.key:<18} 0x{f.spec.ptp_code:04x}  {scale}")
        if f.note:
            print(f"      {f.note}")
    print(
        "\nFilm simulation is applied first: the tone parameters modify a simulation\n"
        "and the camera's enumerations depend on which one is active (D043).\n"
        "A recipe sets the LOOK only — never ISO, shutter speed or exposure mode."
    )
    return EXIT_OK


class _Parser(argparse.ArgumentParser):
    """
    argparse, with its exit code moved out of the camera's range.

    `argparse.ArgumentParser.error()` exits **2**, and this CLI documents 2 as *the
    camera refused — it answered, with a PTP response code*. So an unparseable command
    line — a typo in one of the shell experiment scripts, a missing argument, a
    subcommand that does not exist — reported itself as a statement about the camera,
    from an invocation that never opened a session.

    That is the D045 error class exactly: the retracted "STILL INHIBITED" verdict of
    2026-11-06 came from exit 127 being read as a camera answer. Found while measuring
    the recipe commands' exit codes; it was present in the first increment (D065).
    """

    def error(self, message: str):  # pragma: no cover - argparse exits
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="python3 -m xt1bridge",
        description="Control bridge for a Fujifilm X-T1 with dead dials (Milestone 02).",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="run against the no-camera mock, seeded with this body's recorded state",
    )
    parser.add_argument("--log", metavar="PATH", help="append a command log here")
    parser.add_argument("--timeout", type=int, default=90, metavar="S")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="read and report the camera's state").set_defaults(
        func=cmd_status
    )
    sub.add_parser("props", help="list the registered properties").set_defaults(
        func=cmd_props
    )

    get = sub.add_parser("get", help="read one property")
    get.add_argument("key")
    get.set_defaults(func=cmd_get)

    enum = sub.add_parser("enum", help="list a property's accepted values, live")
    enum.add_argument("key")
    enum.set_defaults(func=cmd_enum)

    setp = sub.add_parser("set", help="write one property and verify it by read-back")
    setp.add_argument("key")
    setp.add_argument("value")
    setp.add_argument(
        "--force-mode",
        action="store_true",
        help=(
            "write even if the camera's profile shows the control surface closed. "
            "The result will not be admissible as evidence about the camera (D009)."
        ),
    )
    setp.set_defaults(func=cmd_set)

    # --- recipes (Milestone 06) ---------------------------------------------------
    from .recipe import DEFAULT_LIBRARY

    recipe = sub.add_parser("recipe", help="film recipes: list, show, validate, apply")
    recipe.add_argument(
        "--library", default=DEFAULT_LIBRARY, metavar="DIR",
        help=f"recipe directory (default {DEFAULT_LIBRARY})",
    )
    rsub = recipe.add_subparsers(dest="recipe_command", required=True)

    rsub.add_parser("list", help="list the recipe library").set_defaults(
        func=cmd_recipe_list
    )
    rsub.add_parser("fields", help="the schema and what each field writes").set_defaults(
        func=cmd_recipe_fields
    )

    show = rsub.add_parser("show", help="print one recipe")
    show.add_argument("recipe", help="a path, or a recipe name from the library")
    show.set_defaults(func=cmd_recipe_show)

    validate = rsub.add_parser(
        "validate", help="check a recipe against the schema — no camera needed"
    )
    validate.add_argument("recipe")
    validate.set_defaults(func=cmd_recipe_validate)

    applyp = rsub.add_parser(
        "apply", help="apply a recipe and verify every parameter by read-back"
    )
    applyp.add_argument("recipe")
    applyp.add_argument(
        "--allow-partial",
        action="store_true",
        help=(
            "apply the applicable parameters even if some cannot be. Off by default: "
            "a half-applied recipe leaves the camera in a state matching no recipe, "
            "and on this body that cannot be noticed by reviewing a frame (F022)."
        ),
    )
    applyp.set_defaults(func=cmd_recipe_apply)

    cap = rsub.add_parser(
        "capture", help="read the camera's current look into a recipe"
    )
    cap.add_argument("--name", default="captured", help="recipe name to record")
    cap.add_argument("-o", "--out", metavar="PATH", help="also write it to this file")
    cap.set_defaults(func=cmd_recipe_capture)

    return parser


#: Commands that open a session against the body. `recipe list/show/validate/fields`
#: are not here: they read a file and never touch the camera, so printing the hand-back
#: reminder after them would train the owner to ignore it.
_CAMERA_COMMANDS = ("status", "get", "enum", "set")
_CAMERA_RECIPE_COMMANDS = ("apply", "capture")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    touched_camera = not args.mock and (
        args.command in _CAMERA_COMMANDS
        or (
            args.command == "recipe"
            and getattr(args, "recipe_command", None) in _CAMERA_RECIPE_COMMANDS
        )
    )
    try:
        return args.func(args)
    except KeyError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except (FileNotFoundError, ValueError) as exc:
        # Recipe resolution and JSON parsing. A usage error, not a camera result —
        # exiting 4 here would be indistinguishable from "nothing was established
        # about the camera", which is a different claim entirely.
        print(f"usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    finally:
        if touched_camera:
            print(HANDBACK)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
