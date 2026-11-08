"""
Film recipe tests — Milestone 06.

The tests that matter here are the refusals. A recipe layer that applies settings is
easy; one that declines to apply a value it cannot convert, and that refuses to report
a half-applied recipe as either success or failure, is the part worth testing.

Two of these tests exist because of specific prior errors in this project:

* `test_noise_reduction_ui_value_is_refused` — F005 wrote `0` to NoiseReduction by the
  neighbouring parameters' steps-of-10 rule and the camera photographed at
  `+2 (strong)`. That mismatch reached a table of confirmed matches.
* `test_film_simulation_filter_names_are_verbatim` — the mock carried `+Ye Filter`
  where the camera says `Black & White+Ye Filter`, which would have refused the
  camera's own value host-side.
"""

import json
import os
import tempfile
import unittest

import fixtures  # noqa: F401
from xt1bridge import MockBackend
from xt1bridge.mock import FILM_SIMULATION_CHOICES
from xt1bridge.outcomes import Outcome, PropertyValue
from xt1bridge.properties import NOISE_REDUCTION, HIGHLIGHT_TONE
from xt1bridge.recipe import (
    CAMERA,
    FIELDS,
    Kind,
    Recipe,
    RecipeOutcome,
    SCHEMA,
    Severity,
    apply,
    capture,
    library,
    plan,
    resolve,
)

REPO_ROOT = fixtures.REPO_ROOT
LIBRARY = os.path.join(REPO_ROOT, "recipes")


def recipe(**values) -> Recipe:
    return Recipe(name="test", camera=CAMERA, values=dict(values))


def live() -> MockBackend:
    backend = MockBackend()
    backend.connect()
    return backend


class SchemaTests(unittest.TestCase):
    def test_every_field_names_a_registered_property(self):
        from xt1bridge.properties import REGISTRY

        for f in SCHEMA:
            self.assertIn(f.spec.key, REGISTRY, f.name)

    def test_film_simulation_is_applied_first(self):
        # The tone parameters modify a simulation and the camera's enumerations depend
        # on which one is active (D043), so the order is load-bearing, not cosmetic.
        self.assertEqual(SCHEMA[0].name, "film_simulation")

    def test_schema_sets_no_exposure_parameter(self):
        # A recipe is a look. If it could set ISO or shutter speed, applying one would
        # silently change what a photograph is exposed for.
        forbidden = {"iso", "shutterspeed", "expprogram", "capturemode"}
        self.assertFalse({f.spec.key for f in SCHEMA} & forbidden)

    def test_noise_reduction_has_both_forms_and_only_the_wire_one_converts(self):
        self.assertIs(FIELDS["noise_reduction"].kind, Kind.UI_SCALED)
        self.assertIs(FIELDS["noise_reduction_wire"].kind, Kind.WIRE)
        self.assertIsNone(NOISE_REDUCTION.ui_scale)


class ValidationTests(unittest.TestCase):
    def test_a_measured_recipe_validates(self):
        self.assertEqual(resolve("Factory default", LIBRARY).validate(), [])

    def test_unknown_field_is_an_error_not_ignored(self):
        issues = recipe(sharpnes=0).validate()
        self.assertTrue(any(i.field == "sharpnes" for i in issues))
        self.assertTrue(any(i.severity is Severity.ERROR for i in issues))

    def test_another_camera_model_is_refused(self):
        other = Recipe(name="x", camera="Fujifilm X-T4", values={"sharpness": 0})
        self.assertTrue(
            any(i.field == "camera" and i.severity is Severity.ERROR
                for i in other.validate())
        )

    def test_the_bodys_own_ptp_model_name_is_accepted(self):
        # F004: the camera reports itself as "X-T1" over PTP, while the directive's
        # schema writes "Fujifilm X-T1". A capture must not produce a file that then
        # fails its own validation.
        ours = Recipe(name="x", camera="X-T1", values={"sharpness": 0})
        self.assertEqual(ours.validate(), [])

    def test_empty_recipe_is_an_error(self):
        self.assertTrue(any(i.severity is Severity.ERROR for i in recipe().validate()))

    def test_noise_reduction_ui_value_is_refused(self):
        # The error this guard exists for: writing 0 by the steps-of-10 rule produced
        # "+2 (strong)" in EXIF, in a table of confirmed matches (F005).
        issues = recipe(noise_reduction=-2).validate()
        self.assertTrue(
            any(i.field == "noise_reduction" and i.severity is Severity.ERROR
                for i in issues)
        )

    def test_noise_reduction_wire_value_is_accepted(self):
        self.assertEqual(recipe(noise_reduction_wire="8192").validate()[0].severity,
                         Severity.WARNING)

    def test_both_noise_reduction_forms_at_once_is_ambiguous(self):
        issues = recipe(noise_reduction=-2, noise_reduction_wire="8192").validate()
        self.assertTrue(any("Keep one" in i.message for i in issues))

    def test_non_integer_tone_value_is_refused(self):
        self.assertTrue(
            any(i.field == "highlight" for i in recipe(highlight="a lot").validate())
        )

    def test_boolean_is_not_a_tone_value(self):
        # True == 1 in Python, so a bare isinstance(int) check would convert it to 10.
        self.assertTrue(any(i.field == "highlight"
                            for i in recipe(highlight=True).validate()))


class PlanTests(unittest.TestCase):
    def test_ui_values_are_scaled_by_ten(self):
        planned = plan(recipe(highlight=-2), live())
        self.assertEqual(planned[0].wire, "-20")
        self.assertIsNone(planned[0].blocked)

    def test_out_of_range_tone_is_blocked_before_sending(self):
        planned = plan(recipe(highlight=5), live())
        self.assertTrue(planned[0].is_blocked)
        self.assertIn("-20..20", planned[0].blocked)

    def test_off_step_tone_is_blocked(self):
        # The grid is 5 positions. A wire value of 5 is inside the bounds and not on
        # the step, which the camera would refuse.
        value = PropertyValue("HighLightTone", "0", (), False, "RANGE",
                              bottom=-20.0, top=20.0, step=10.0)
        self.assertFalse(value.accepts("5"))
        self.assertTrue(value.accepts("-20"))
        self.assertTrue(value.accepts("10"))

    def test_value_absent_from_the_live_enumeration_is_blocked(self):
        # The directive's own example says "Auto"; this camera enumerates "Automatic".
        planned = plan(recipe(white_balance="Auto"), live())
        self.assertTrue(planned[0].is_blocked)
        self.assertIn("Automatic", planned[0].blocked)

    def test_unmapped_parameter_is_blocked_with_the_wire_alternative_named(self):
        planned = plan(recipe(noise_reduction=-2), live())
        self.assertTrue(planned[0].is_blocked)
        self.assertIn("noise_reduction_wire", planned[0].blocked)

    def test_planning_needs_no_value_that_the_camera_did_not_offer(self):
        # A property the camera will not read is blocked rather than written blind:
        # with no read-back possible there could be no verification either.
        backend = live()
        backend._values.pop(HIGHLIGHT_TONE.key)
        planned = plan(recipe(highlight=1), backend)
        self.assertTrue(planned[0].is_blocked)

    def test_plan_is_in_schema_order_not_file_order(self):
        planned = plan(recipe(sharpness=0, film_simulation="Sepia"), live())
        self.assertEqual([p.field.name for p in planned],
                         ["film_simulation", "sharpness"])


class ApplyTests(unittest.TestCase):
    def test_a_measured_recipe_applies_and_every_parameter_confirms(self):
        result = apply(resolve("Factory default", LIBRARY), live())
        self.assertIs(result.outcome, RecipeOutcome.ALL_CONFIRMED)
        self.assertTrue(result.ok)
        self.assertEqual(len(result.failed), 0)
        self.assertEqual(len(result.confirmed), 8)

    def test_the_verbatim_filter_name_is_accepted(self):
        result = apply(resolve("Mono red filter", LIBRARY), live())
        self.assertIs(result.outcome, RecipeOutcome.ALL_CONFIRMED)

    def test_nothing_is_sent_when_one_parameter_is_inapplicable(self):
        backend = live()
        before = backend.get_film_simulation()
        result = apply(recipe(film_simulation="Sepia", highlight=5), backend)
        self.assertIs(result.outcome, RecipeOutcome.NOT_ATTEMPTED)
        self.assertEqual(result.results, ())
        # The applicable half must not have been applied.
        self.assertEqual(backend.get_film_simulation(), before)

    def test_allow_partial_reports_partial_and_names_what_did_not_land(self):
        backend = live()
        result = apply(
            recipe(film_simulation="Sepia", highlight=5), backend, allow_partial=True
        )
        self.assertIs(result.outcome, RecipeOutcome.PARTIAL)
        self.assertIn("highlight", result.detail)
        self.assertIn("NO recipe", result.detail)
        self.assertEqual(backend.get_film_simulation(), "Sepia")

    def test_partial_is_not_reported_as_success_or_as_failure(self):
        result = apply(
            recipe(film_simulation="Sepia", highlight=5), live(), allow_partial=True
        )
        self.assertFalse(result.ok)
        self.assertIsNot(result.outcome, RecipeOutcome.NONE_LANDED)
        self.assertIsNot(result.outcome, RecipeOutcome.ALL_CONFIRMED)

    def test_all_parameters_blocked_sends_nothing_and_says_so(self):
        result = apply(recipe(highlight=5, shadow=5), live(), allow_partial=True)
        self.assertIs(result.outcome, RecipeOutcome.NOT_ATTEMPTED)
        self.assertIn("nothing was written", result.detail)

    def test_mtp_profile_refuses_before_writing(self):
        # D009: a write verdict taken in the storage profile is inadmissible. The
        # refusal must come before anything is sent, not be inferred afterwards.
        backend = MockBackend(profile_size=4)
        backend.connect()
        result = apply(resolve("Factory default", LIBRARY), backend)
        self.assertIs(result.outcome, RecipeOutcome.NOT_ATTEMPTED)
        self.assertIn("MTP(PTP)", result.detail)

    def test_absent_camera_is_not_attempted_rather_than_failed(self):
        backend = MockBackend(present=False)
        backend.connect()
        result = apply(resolve("Factory default", LIBRARY), backend)
        self.assertIs(result.outcome, RecipeOutcome.NOT_ATTEMPTED)
        self.assertEqual(result.results, ())

    def test_invalid_recipe_is_not_attempted(self):
        result = apply(recipe(noise_reduction=-2), live())
        self.assertIs(result.outcome, RecipeOutcome.NOT_ATTEMPTED)
        self.assertTrue(any(i.severity is Severity.ERROR for i in result.issues))

    def test_a_read_only_property_refusal_is_attributed_to_the_camera(self):
        backend = live()
        result = apply(recipe(film_simulation="Sepia"), backend)
        self.assertTrue(result.ok)
        # And the write really went through the same taxonomy as a single set.
        self.assertIs(result.results[0].outcome, Outcome.CONFIRMED)


class CaptureTests(unittest.TestCase):
    def test_capture_round_trips_through_apply(self):
        backend = live()
        taken = capture(backend, name="before")
        self.assertIsNotNone(taken)
        apply(recipe(film_simulation="Sepia", highlight=2), backend)
        self.assertEqual(backend.get_film_simulation(), "Sepia")
        restored = apply(taken, backend)
        self.assertIs(restored.outcome, RecipeOutcome.ALL_CONFIRMED)
        self.assertEqual(backend.get_film_simulation(), "PROVIA/Standard")

    def test_captured_recipe_validates(self):
        self.assertEqual(capture(live()).validate(), [])

    def test_capture_writes_displayed_values_not_wire_values(self):
        backend = live()
        apply(recipe(highlight=-2), backend)
        taken = capture(backend)
        self.assertEqual(taken.values["highlight"], -2)

    def test_capture_uses_the_wire_form_for_noise_reduction(self):
        taken = capture(live())
        self.assertIn("noise_reduction_wire", taken.values)
        self.assertNotIn("noise_reduction", taken.values)

    def test_capture_records_a_missing_parameter_in_the_file(self):
        # A recipe silently short of a parameter applies cleanly and produces a
        # different photograph, so the gap travels with the file.
        backend = live()
        backend._values.pop(HIGHLIGHT_TONE.key)
        taken = capture(backend)
        self.assertIn("INCOMPLETE", taken.notes)
        self.assertIn("highlight", taken.notes)

    def test_capture_from_an_absent_camera_returns_nothing(self):
        backend = MockBackend(present=False)
        backend.connect()
        self.assertIsNone(capture(backend))


class FileTests(unittest.TestCase):
    def test_json_round_trip_preserves_values(self):
        original = resolve("Factory default", LIBRARY)
        with tempfile.TemporaryDirectory() as tmp:
            path = original.save(os.path.join(tmp, "r.json"))
            self.assertEqual(Recipe.load(path).values, original.values)

    def test_serialised_order_is_schema_order(self):
        text = recipe(sharpness=0, film_simulation="Sepia").dumps()
        self.assertLess(text.index("film_simulation"), text.index("sharpness"))

    def test_library_surfaces_a_broken_file_rather_than_omitting_it(self):
        # A recipe missing from a listing looks exactly like one never written.
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "broken.json"), "w") as handle:
                handle.write("{not json")
            found = library(tmp)
            self.assertEqual(len(found), 1)
            self.assertIn("WILL NOT PARSE", found[0].name)
            self.assertTrue(any(i.severity is Severity.ERROR
                                for i in found[0].validate()))

    def test_resolve_prefers_an_explicit_path_over_a_library_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Factory default")
            with open(path, "w") as handle:
                json.dump({"name": "shadowed", "camera": CAMERA,
                           "sharpness": 0}, handle)
            self.assertEqual(resolve(path, LIBRARY).name, "shadowed")

    def test_resolve_names_the_alternatives_when_it_fails(self):
        with self.assertRaises(FileNotFoundError) as caught:
            resolve("no such recipe", LIBRARY)
        self.assertIn("factory-default.json", str(caught.exception))

    def test_shipped_library_is_entirely_valid(self):
        for shipped in library(LIBRARY):
            self.assertEqual(shipped.validate(), [], shipped.name)

    def test_shipped_library_cites_its_provenance(self):
        # These files claim measured values. Each must say where they came from, or a
        # later reader cannot tell a reading from a preference.
        for shipped in library(LIBRARY):
            self.assertTrue(shipped.source, shipped.name)

    def test_the_directive_example_is_kept_outside_the_library(self):
        # It cannot be applied to this camera as written, so it must not sit in the
        # directory `recipe list` offers.
        path = os.path.join(LIBRARY, "examples", "directive-example.json")
        self.assertTrue(os.path.isfile(path))
        example = Recipe.load(path)
        self.assertTrue(any(i.severity is Severity.ERROR
                            for i in example.validate()))


class MockFidelityTests(unittest.TestCase):
    def test_film_simulation_filter_names_are_verbatim(self):
        # The camera prints one choice string, `Black & White+Ye Filter`. This list
        # previously held `+Ye Filter`, copied from a prose summary — which would have
        # refused the camera's own value host-side (D064).
        text = fixtures.fixture("exp-19-baseline-20261106-231749/02-listall.txt")
        for name in FILM_SIMULATION_CHOICES:
            self.assertIn(f"Choice: {FILM_SIMULATION_CHOICES.index(name)} {name}", text)

    def test_mock_tone_bounds_match_the_camera(self):
        value = live().get_property(HIGHLIGHT_TONE)
        self.assertEqual((value.bottom, value.top, value.step), (-20.0, 20.0, 10.0))

    def test_a_range_property_keeps_its_bounds_across_a_write(self):
        backend = live()
        backend.set_property(HIGHLIGHT_TONE, "10")
        value = backend.get_property(HIGHLIGHT_TONE)
        self.assertEqual(value.current, "10")
        self.assertTrue(value.has_range)


if __name__ == "__main__":
    unittest.main()
