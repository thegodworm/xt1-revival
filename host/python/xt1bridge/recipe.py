"""
Film recipes — Milestone 06.

A recipe is a named set of image-look settings, stored as JSON, applied to the camera
and **verified against it afterwards**. The directive's §6 schema is supported verbatim
as the on-disk form, because it is what the owner wrote and what any other tool reading
these files will expect:

    {
      "name": "Example Recipe",
      "camera": "Fujifilm X-T1",
      "film_simulation": "Classic Chrome",
      "highlight": 1,
      "shadow": 1,
      "color": 2,
      "sharpness": 0,
      "noise_reduction": -2,
      "white_balance": "Auto"
    }

Milestone 06 was expected to be gated on a capability nobody had. It is not: all eight
of these parameters were verified to take effect in the EXIF of real frames on
2026-11-05 (F005), on stock firmware, which is why this module is being written years
earlier in the plan than the roadmap placed it.

Three things in this module are not obvious and are the reason it is not a thin loop
over `set_property`.

**1. Two fields of the directive's own example cannot be applied, and are refused
rather than approximated.**

`noise_reduction: -2` has no established mapping to the camera's wire values. The body
enumerates five members in steps of 4096, not ±20 in steps of 10 like its neighbours
(F005, `properties.NOISE_REDUCTION`). Converting it by the neighbours' rule produced
`+2 (strong)` in EXIF where the rule predicts `0 (normal)` — and the failure mode is a
silently wrong photograph, not an error, which directive §3.3 forbids outright. So a
displayed noise-reduction value is **refused**, and `noise_reduction_wire` is provided
as the explicit way to say what you actually mean.

`white_balance: "Auto"` is not a value this camera has. It enumerates `Automatic`. That
is caught by validating against the camera's live enumeration rather than against a
list in this file.

**2. A partly applied recipe is its own outcome, and the worst one to report as
either success or failure.**

If five parameters land and three do not, the camera is in a state that matches **no
recipe at all** — not the one requested, and no longer the one before it. A photograph
taken then is attributable to nothing. `RecipeOutcome.PARTIAL` exists to say that, and
`apply()` reports which parameters landed and which did not, by name.

**3. Film simulation is applied first, and deliberately.**

The tone parameters modify a film simulation; on Fuji bodies the available set depends
on it (`ColorMode` is not meaningful in monochrome). The enumerations are read live per
parameter, so applying the simulation first means the rest are validated against what
the camera accepts *in the state the recipe asks for*, not the state it started in.
That ordering is a consequence of D043 — these enumerations are dynamic — rather than a
preference.

Nothing here writes ISO, shutter speed, exposure mode or drive mode. A recipe is a
*look*, and conflating it with exposure would mean applying a recipe changes what a
photograph is exposed for.
"""

from __future__ import annotations

import enum
import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .backend import CameraBackend
from .outcomes import Outcome, WriteResult
from .properties import (
    COLOUR,
    DYNAMIC_RANGE,
    FILM_SIMULATION,
    HIGHLIGHT_TONE,
    NOISE_REDUCTION,
    PropertySpec,
    SHADOW_TONE,
    SHARPNESS,
    WHITE_BALANCE,
)

#: The camera this project is about. A recipe naming a different body is refused: the
#: enumerations are model-specific (this one has no DR800, no ACROS, no Eterna) and
#: applying an X-T4 recipe here would refuse half its parameters one at a time with no
#: explanation of why.
CAMERA = "Fujifilm X-T1"

#: Model names treated as this camera. `X-T1` is what the body itself reports over PTP
#: (F004); `Fujifilm X-T1` is what the directive's schema writes.
CAMERA_ALIASES = ("fujifilm x-t1", "x-t1")


class Kind(enum.Enum):
    """How a recipe field's value relates to the value on the wire."""

    #: The string goes to the camera unchanged, and must be one the camera enumerates.
    LITERAL = "literal"
    #: A displayed number — the directive's ±2 — multiplied by the property's scale.
    UI_SCALED = "ui_scaled"
    #: A raw wire value, passed through with no conversion. The escape hatch for
    #: properties whose UI mapping is not established.
    WIRE = "wire"


@dataclass(frozen=True)
class Field:
    """One recipe field and the property it writes."""

    name: str
    spec: PropertySpec
    kind: Kind
    note: str = ""


#: The schema, in **application order**. Film simulation first — see the module
#: docstring, §3. White balance second because it is the other literal-valued
#: parameter and independent of the tone block.
SCHEMA: Tuple[Field, ...] = (
    Field("film_simulation", FILM_SIMULATION, Kind.LITERAL),
    Field("white_balance", WHITE_BALANCE, Kind.LITERAL),
    Field("dynamic_range", DYNAMIC_RANGE, Kind.LITERAL,
          "The displayed number as a string: 100 / 200 / 400, or 65535 for DR AUTO. "
          "This body offers no DR800."),
    Field("highlight", HIGHLIGHT_TONE, Kind.UI_SCALED),
    Field("shadow", SHADOW_TONE, Kind.UI_SCALED),
    Field("color", COLOUR, Kind.UI_SCALED),
    Field("sharpness", SHARPNESS, Kind.UI_SCALED),
    Field("noise_reduction", NOISE_REDUCTION, Kind.UI_SCALED,
          "REFUSED by design: no established UI mapping. Use noise_reduction_wire."),
    Field("noise_reduction_wire", NOISE_REDUCTION, Kind.WIRE,
          "One of the camera's own enumerated values: 0, 4096, 8192, 12288, 16384. "
          "8192 is what a factory-reset body reads, i.e. '0 (normal)'."),
)

FIELDS: Dict[str, Field] = {f.name: f for f in SCHEMA}

#: Fields that are metadata, not settings. Anything else unrecognised is an error
#: rather than being ignored — a typo'd `sharpnes` that is silently dropped applies a
#: recipe missing a parameter and reports success.
METADATA_FIELDS = ("name", "camera", "notes", "source", "author", "version")


class Severity(enum.Enum):
    #: The recipe cannot be applied as written. Nothing is sent.
    ERROR = "error"
    #: Applicable, but something about it is worth printing.
    WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    severity: Severity
    field: Optional[str]
    message: str

    def __str__(self) -> str:
        where = f"{self.field}: " if self.field else ""
        return f"{self.severity.value.upper()}  {where}{self.message}"


@dataclass(frozen=True)
class Recipe:
    """
    A recipe as loaded from disk. Values are kept **as written**, unconverted.

    Conversion happens in `plan()`, against the camera, so that a recipe object can be
    inspected, printed and validated without a camera present and without this class
    having to encode a mapping that may be refused.
    """

    name: str
    camera: str = CAMERA
    values: Dict[str, object] = field(default_factory=dict)
    notes: str = ""
    source: str = ""
    path: Optional[str] = None

    # --- construction -----------------------------------------------------------

    @classmethod
    def from_dict(cls, data: dict, *, path: Optional[str] = None) -> "Recipe":
        if not isinstance(data, dict):
            raise ValueError("a recipe must be a JSON object")
        values = {k: v for k, v in data.items() if k not in METADATA_FIELDS}
        return cls(
            name=str(data.get("name") or "(unnamed)"),
            camera=str(data.get("camera") or CAMERA),
            values=values,
            notes=str(data.get("notes") or ""),
            source=str(data.get("source") or ""),
            path=path,
        )

    @classmethod
    def load(cls, path: str) -> "Recipe":
        with open(path, encoding="utf-8") as handle:
            return cls.from_dict(json.load(handle), path=path)

    def to_dict(self) -> dict:
        out: dict = {"name": self.name, "camera": self.camera}
        # Schema order, not insertion order, so two recipes diff cleanly.
        for f in SCHEMA:
            if f.name in self.values:
                out[f.name] = self.values[f.name]
        for extra in sorted(set(self.values) - set(FIELDS)):
            out[extra] = self.values[extra]
        if self.notes:
            out["notes"] = self.notes
        if self.source:
            out["source"] = self.source
        return out

    def dumps(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    def save(self, path: str) -> str:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.dumps())
        return path

    # --- validation -------------------------------------------------------------

    def validate(self) -> List[Issue]:
        """
        Check the recipe against the schema. **No camera needed, and no camera used.**

        This catches what can be known from the file alone: an unknown field, a
        non-numeric tone value, a body it was not written for, and the two fields that
        are refused by design. It deliberately does *not* check values against
        enumerations — those are dynamic and belong to the live camera (D043), so that
        check lives in `plan()`.
        """
        issues: List[Issue] = []

        if self.camera.strip().casefold() not in CAMERA_ALIASES:
            issues.append(Issue(
                Severity.ERROR, "camera",
                f"written for {self.camera!r}, not {CAMERA!r}. Film-simulation and "
                f"dynamic-range enumerations are model-specific; applying another "
                f"body's recipe here refuses parameters one at a time with no "
                f"explanation.",
            ))

        if not self.values:
            issues.append(Issue(
                Severity.ERROR, None,
                "no settings in this recipe — nothing would be applied, and an empty "
                "apply reporting success is the exact failure this project guards "
                "against",
            ))

        for key, value in sorted(self.values.items()):
            f = FIELDS.get(key)
            if f is None:
                issues.append(Issue(
                    Severity.ERROR, key,
                    f"unknown field. Known: {', '.join(sorted(FIELDS))}. Unknown "
                    f"fields are an error rather than ignored: a silently dropped "
                    f"'sharpnes' applies a recipe missing a parameter and reports "
                    f"success.",
                ))
                continue

            if f.kind is Kind.UI_SCALED:
                if f.spec.ui_scale is None:
                    issues.append(Issue(
                        Severity.ERROR, key,
                        f"this parameter has no established mapping from a displayed "
                        f"value to the camera's wire value, so {value!r} cannot be "
                        f"converted. Use '{key}_wire' with one of the camera's own "
                        f"enumerated values. Converting it by the neighbouring "
                        f"parameters' rule has been tried: it produced '+2 (strong)' "
                        f"in EXIF where the rule predicts '0 (normal)' (F005).",
                    ))
                    continue
                if isinstance(value, bool) or not isinstance(value, int):
                    issues.append(Issue(
                        Severity.ERROR, key,
                        f"expected a whole number, got {value!r}",
                    ))
                    continue

            if f.kind in (Kind.LITERAL, Kind.WIRE) and not isinstance(
                value, (str, int)
            ):
                issues.append(Issue(
                    Severity.ERROR, key, f"expected a string or number, got {value!r}"
                ))

        # Both forms of the same property is ambiguous: the two would be written in
        # schema order and the second would overwrite the first, so the file's meaning
        # would depend on a detail nobody reading it can see.
        if "noise_reduction" in self.values and "noise_reduction_wire" in self.values:
            issues.append(Issue(
                Severity.ERROR, "noise_reduction",
                "both 'noise_reduction' and 'noise_reduction_wire' are present and "
                "they write the same property. Keep one.",
            ))

        if set(self.values) == {"noise_reduction_wire"}:
            issues.append(Issue(
                Severity.WARNING, None,
                "this recipe sets noise reduction only; every other aspect of the "
                "look stays whatever the camera currently holds",
            ))

        return issues

    @property
    def fields_present(self) -> Tuple[str, ...]:
        return tuple(f.name for f in SCHEMA if f.name in self.values)


# ---------------------------------------------------------------------------
# planning and applying
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlannedWrite:
    field: Field
    requested: object
    #: The value that will go on the wire, or None when it could not be determined.
    wire: Optional[str]
    #: What the camera said about this value in this session: True accepted,
    #: False refused, None it gave us nothing to check against.
    camera_would_accept: Optional[bool] = None
    blocked: Optional[str] = None

    @property
    def is_blocked(self) -> bool:
        return self.blocked is not None


class RecipeOutcome(enum.Enum):
    """
    The result of applying a whole recipe. `PARTIAL` is the member that matters.

    `ALL_CONFIRMED` is the only member meaning the camera is in the state the recipe
    describes — the same discipline as `Outcome.CONFIRMED` for a single write, for the
    same reason.
    """

    ALL_CONFIRMED = "all_confirmed"
    #: Some parameters landed and some did not. The camera is now in a state that
    #: matches **no recipe** — neither the one requested nor the one it held before.
    #: A frame taken in it is attributable to nothing, which is why this is reported
    #: loudly rather than rolled into a success or a failure.
    PARTIAL = "partial"
    #: Attempted, nothing landed.
    NONE_LANDED = "none_landed"
    #: Refused before any write was sent: validation failed, or the control surface
    #: was not open. The camera was not touched.
    NOT_ATTEMPTED = "not_attempted"


@dataclass(frozen=True)
class RecipeResult:
    recipe_name: str
    outcome: RecipeOutcome
    results: Tuple[WriteResult, ...] = ()
    issues: Tuple[Issue, ...] = ()
    skipped: Tuple[PlannedWrite, ...] = ()
    detail: str = ""

    @property
    def confirmed(self) -> Tuple[WriteResult, ...]:
        return tuple(r for r in self.results if r.outcome is Outcome.CONFIRMED)

    @property
    def failed(self) -> Tuple[WriteResult, ...]:
        return tuple(r for r in self.results if r.outcome is not Outcome.CONFIRMED)

    @property
    def ok(self) -> bool:
        return self.outcome is RecipeOutcome.ALL_CONFIRMED

    def __str__(self) -> str:
        head = f"{self.recipe_name}: {self.outcome.value.upper()}"
        if self.results:
            head += f" ({len(self.confirmed)}/{len(self.results)} confirmed)"
        if self.detail:
            head += f" — {self.detail}"
        return head


def plan(recipe: Recipe, backend: CameraBackend) -> List[PlannedWrite]:
    """
    Work out what would be written, checking each value against the camera **now**.

    Enumerations are read live, one property at a time, because they are dynamic
    (D043): the same ISO property offered 17 members on one day and 21 the next. A
    cached list would refuse values the camera takes.

    A value the camera does not offer is marked `blocked` here rather than being sent,
    and the message says so — this host refusing is not the camera refusing (D049).
    """
    planned: List[PlannedWrite] = []

    for f in SCHEMA:
        if f.name not in recipe.values:
            continue
        raw = recipe.values[f.name]

        if f.kind is Kind.UI_SCALED and f.spec.ui_scale is None:
            planned.append(PlannedWrite(
                f, raw, None,
                blocked=(
                    "no established displayed-to-wire mapping for this parameter; "
                    f"use {f.name}_wire"
                ),
            ))
            continue

        if f.kind is Kind.UI_SCALED:
            wire = str(int(raw) * int(f.spec.ui_scale))
        else:
            wire = str(raw)

        value = backend.get_property(f.spec)
        if value is None:
            planned.append(PlannedWrite(
                f, raw, wire,
                blocked=(
                    "the camera did not answer a read of this property, so there is "
                    "nothing to validate against and no read-back would be possible"
                ),
            ))
            continue

        verdict = value.accepts(wire)
        if verdict is False:
            if value.choices:
                offered = f"{len(value.choices)} values: {', '.join(value.choices)}"
            else:
                offered = (
                    f"{value.bottom:g}..{value.top:g} step {value.step:g}"
                    f" (displayed {value.bottom / f.spec.ui_scale:g}"
                    f"..{value.top / f.spec.ui_scale:g})"
                    if f.spec.ui_scale else
                    f"{value.bottom:g}..{value.top:g} step {value.step:g}"
                )
            planned.append(PlannedWrite(
                f, raw, wire, camera_would_accept=False,
                blocked=(
                    f"the camera does not offer {wire!r} in this session. It offers "
                    f"{offered}"
                ),
            ))
            continue

        planned.append(PlannedWrite(f, raw, wire, camera_would_accept=verdict))

    return planned


def apply(
    recipe: Recipe,
    backend: CameraBackend,
    *,
    allow_partial: bool = False,
) -> RecipeResult:
    """
    Apply a recipe and verify every parameter by read-back.

    Refuses before sending anything if validation fails, if the control surface is not
    open, or if any parameter is blocked — unless `allow_partial` is set.

    **Why all-or-nothing is the default.** A half-applied recipe leaves the camera in a
    state matching no recipe, and the owner has no way to see that from the back of
    this body: the playback and delete buttons do not work, so a wrong look cannot be
    noticed by reviewing a frame (F022). So a recipe that cannot be applied in full is
    not started, and `allow_partial=True` has to be asked for explicitly and reports
    `PARTIAL` when it happens.
    """
    issues = tuple(recipe.validate())
    if any(i.severity is Severity.ERROR for i in issues):
        return RecipeResult(
            recipe.name, RecipeOutcome.NOT_ATTEMPTED, issues=issues,
            detail="the recipe did not validate; nothing was sent",
        )

    state = backend.get_camera_state()
    if state is None:
        return RecipeResult(
            recipe.name, RecipeOutcome.NOT_ATTEMPTED, issues=issues,
            detail="the camera did not answer; nothing was sent",
        )
    if not state.control_surface_live:
        return RecipeResult(
            recipe.name, RecipeOutcome.NOT_ATTEMPTED, issues=issues,
            detail=(
                f"the control surface is not open — {state.tether_profile} "
                f"({state.tether_profile_size} properties). A result from this mode "
                f"would say nothing about the camera (D009)."
            ),
        )

    planned = plan(recipe, backend)
    blocked = tuple(p for p in planned if p.is_blocked)
    if blocked and not allow_partial:
        return RecipeResult(
            recipe.name, RecipeOutcome.NOT_ATTEMPTED, issues=issues, skipped=blocked,
            detail=(
                f"{len(blocked)} of {len(planned)} parameters cannot be applied, so "
                f"none were sent. Applying the rest would leave the camera in a state "
                f"matching no recipe. Pass allow_partial to do it anyway."
            ),
        )

    results: List[WriteResult] = []
    for item in planned:
        if item.is_blocked:
            continue
        results.append(backend.set_property(item.field.spec, item.wire or ""))

    confirmed = sum(1 for r in results if r.outcome is Outcome.CONFIRMED)
    if not results:
        return RecipeResult(
            recipe.name, RecipeOutcome.NOT_ATTEMPTED, (), issues, blocked,
            detail=(
                f"all {len(blocked)} parameters were blocked before sending, so "
                f"nothing was written and the camera is unchanged"
            ),
        )
    if confirmed == len(results) and not blocked:
        outcome = RecipeOutcome.ALL_CONFIRMED
    elif confirmed == 0:
        outcome = RecipeOutcome.NONE_LANDED
    else:
        outcome = RecipeOutcome.PARTIAL

    detail = ""
    if outcome is RecipeOutcome.PARTIAL:
        # Both kinds of miss are named: a write the camera did not take, and a
        # parameter that was never sent. To the photograph they are the same thing —
        # a value the recipe asked for that the camera is not holding.
        names = [r.prop for r in results if r.outcome is not Outcome.CONFIRMED]
        names += [f"{p.field.name} (not sent)" for p in blocked]
        detail = (
            f"the camera is now in a state matching NO recipe — these did not land: "
            f"{', '.join(names)}"
        )
    return RecipeResult(
        recipe.name, outcome, tuple(results), issues, blocked, detail
    )


def capture(
    backend: CameraBackend,
    *,
    name: str = "captured",
    notes: str = "",
) -> Optional[Recipe]:
    """
    Read the camera's current look into a recipe. The inverse of `apply`.

    Needed for a reason specific to this body. Its own settings have been wiped twice
    by factory resets it performed on itself (F016), and it has **no USB backup/restore
    mode** — that arrived on later Fujifilm processors, and this body's connection menu
    has three entries where an X-T3 has five (F018). So the only settings backup
    available for this camera is one taken over the tether, which is this function.

    UI-scaled parameters are written back as **displayed** values so the file is
    human-readable and matches the directive's schema. Noise reduction is written as
    `noise_reduction_wire`, because the displayed form of it is not knowable from the
    wire value.
    """
    values: Dict[str, object] = {}
    missing: List[str] = []

    for f in SCHEMA:
        # A parameter with no established displayed-to-wire mapping is captured
        # through its `_wire` sibling instead, which is the same property read as the
        # camera reports it. Skipping the UI form avoids writing a displayed number
        # nobody can derive.
        if f.kind is Kind.UI_SCALED and f.spec.ui_scale is None:
            continue

        value = backend.get_property(f.spec)
        if value is None or not value.answered:
            missing.append(f.name)
            continue

        if f.kind is Kind.UI_SCALED:
            try:
                number = int(round(float(value.current) / int(f.spec.ui_scale)))
            except (TypeError, ValueError):
                missing.append(f.name)
                continue
            values[f.name] = number
        else:
            values[f.name] = value.current

    if not values:
        return None

    note_parts = [notes] if notes else []
    if missing:
        # Recorded in the file rather than only printed, so a recipe that is missing a
        # parameter says so wherever it is read from. A file silently short of a
        # parameter applies cleanly and produces a different photograph.
        note_parts.append(
            "INCOMPLETE — the camera gave no value for: " + ", ".join(missing)
        )
    return Recipe(
        name=name,
        camera=CAMERA,
        values=values,
        notes=" · ".join(note_parts),
        source="read from the camera over USB PTP",
    )


# ---------------------------------------------------------------------------
# the on-disk library
# ---------------------------------------------------------------------------

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DEFAULT_LIBRARY = os.path.join(_REPO_ROOT, "recipes")


def library(directory: str = DEFAULT_LIBRARY) -> List[Recipe]:
    """
    Every `.json` recipe in a directory, sorted by filename.

    A file that will not parse is **not skipped**. It is surfaced as a Recipe whose
    validation fails, so `recipe list` shows it as broken rather than omitting it —
    a recipe silently missing from a listing looks exactly like one that was never
    written.
    """
    out: List[Recipe] = []
    if not os.path.isdir(directory):
        return out
    for entry in sorted(os.listdir(directory)):
        if not entry.endswith(".json"):
            continue
        path = os.path.join(directory, entry)
        try:
            out.append(Recipe.load(path))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            out.append(Recipe(
                name=f"{entry} — WILL NOT PARSE",
                camera="?",
                values={},
                notes=str(exc),
                path=path,
            ))
    return out


def resolve(reference: str, directory: str = DEFAULT_LIBRARY) -> Recipe:
    """
    Load a recipe by path, or by name from the library.

    Tried in that order so an explicit path always wins over a same-named library
    entry.
    """
    if os.path.isfile(reference):
        return Recipe.load(reference)

    wanted = reference.casefold()
    candidates = [
        r for r in library(directory)
        if r.name.casefold() == wanted
        or (r.path and os.path.basename(r.path).casefold() in (
            wanted, f"{wanted}.json"
        ))
    ]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        known = ", ".join(sorted(
            os.path.basename(r.path or "") for r in library(directory)
        )) or "(none)"
        raise FileNotFoundError(
            f"no recipe at {reference!r} and none by that name in {directory}. "
            f"Available: {known}"
        )
    raise ValueError(
        f"{reference!r} matches {len(candidates)} recipes in {directory}; "
        f"give the path instead"
    )


__all__ = [
    "CAMERA",
    "Field",
    "Issue",
    "Kind",
    "Recipe",
    "RecipeOutcome",
    "RecipeResult",
    "PlannedWrite",
    "SCHEMA",
    "Severity",
    "apply",
    "capture",
    "library",
    "plan",
    "resolve",
]
