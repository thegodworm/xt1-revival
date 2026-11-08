"""
Classifier tests — the ones that matter.

Each case feeds a real recorded invocation through `classify_write` and asserts the
outcome. Two of these cases were decided **wrongly by hand** at the time they happened
and had to be retracted, so they are regression tests against specific mistakes rather
than hypotheticals:

* `test_host_refusal_is_not_a_camera_refusal` — ten DRIVE attempts were reported as
  "the camera refused" for two days (F020).
* `test_invocation_that_never_ran_is_INVALID` — exit 127 produced a full "STILL
  INHIBITED" verdict on 2026-11-06 (D044/D045).
"""

import unittest

from fixtures import fixture
from xt1bridge.classify import classify_write
from xt1bridge.outcomes import Outcome
from xt1bridge.properties import (
    CAPTURE_MODE,
    ISO,
    PRIORITY_MODE,
    SET_USB_MODE,
    SHUTTER_SPEED,
)


class TestConfirmed(unittest.TestCase):
    def test_write_that_landed_is_CONFIRMED(self):
        """
        exp-10 .../02-slow.txt — shutterspeed written 1/15, camera reads 1/15.
        The one outcome that means the setting took effect.
        """
        text = fixture("exp-10-unblock-20261105-113932/02-slow.txt")
        result = classify_write(SHUTTER_SPEED, "1/15", 0, text)
        self.assertEqual(result.outcome, Outcome.CONFIRMED)
        self.assertEqual(result.observed, "1/15")
        self.assertTrue(result.ok)

    def test_verified_restore_is_CONFIRMED(self):
        """exp-10 .../03-restored.txt — the restore that verified itself."""
        text = fixture("exp-10-unblock-20261105-113932/03-restored.txt")
        self.assertEqual(
            classify_write(SHUTTER_SPEED, "1/125", 0, text).outcome,
            Outcome.CONFIRMED,
        )

    def test_confirmed_is_the_only_success(self):
        for outcome in Outcome:
            self.assertEqual(
                outcome.is_success, outcome is Outcome.CONFIRMED, msg=str(outcome)
            )


class TestCameraRefusal(unittest.TestCase):
    def test_camera_raised_code_is_REFUSED_BY_CAMERA(self):
        """
        exp-09 .../01-slow.txt — shutterspeed 1/15 refused with 0x2019, and the camera
        still reads its old 1/125. A code the camera raised is the only thing that
        licenses blaming the camera (D049).
        """
        text = fixture("exp-09-autoiso-113414/01-slow.txt")
        result = classify_write(SHUTTER_SPEED, "1/15", 0, text)
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_CAMERA)
        self.assertEqual(result.ptp_code, 0x2019)
        self.assertEqual(result.observed, "1/125")
        self.assertTrue(result.outcome.is_camera_answer)

    def test_iso_write_refusal_in_a_later_session(self):
        """exp-07 rearm2 attempt-1 — ISO 320 refused with 0x2019, reads 1600."""
        text = fixture("exp-07-rearm-20261105-112809/attempt-1.txt")
        result = classify_write(ISO, "320", 0, text)
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_CAMERA)
        self.assertEqual(result.ptp_code, 0x2019)


class TestErrorIsolation(unittest.TestCase):
    """
    The 2026-11-05 11:22:48 lesson: one invocation, one property refused, another
    landed. Attribution has to be per-property or the good write is lost.
    """

    def setUp(self):
        self.text = fixture("exp-09-autoiso-113414/01-slow.txt")

    def test_another_propertys_refusal_does_not_touch_this_one(self):
        """
        `prioritymode` and `shutterspeed` both failed here. ISO was never written —
        so asking "was ISO set to 320?" against this output must answer MISMATCH (the
        camera is demonstrably at 1600), not REFUSED.
        """
        result = classify_write(ISO, "320", 0, self.text)
        self.assertEqual(result.outcome, Outcome.MISMATCH)
        self.assertEqual(result.observed, "1600")
        self.assertIsNone(result.ptp_code)

    def test_the_property_that_did_fail_is_still_attributed(self):
        result = classify_write(PRIORITY_MODE, "USB", 0, self.text)
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_CAMERA)


class TestHostRefusal(unittest.TestCase):
    def test_host_refusal_is_not_a_camera_refusal(self):
        """
        F020. Ten DRIVE attempts across two sessions 22 hours apart sent **zero**
        0x1016 requests: libgphoto2 checked `Single` against its own copy of the
        camera's enumeration, failed to find it, and aborted. Reported for two days as
        "the camera refused".

        REFUSED_BY_HOST must not count as evidence about the camera.
        """
        text = fixture("exp-19-baseline-20261106-231749/10-drive-debug.txt")
        result = classify_write(CAPTURE_MODE, "Single", 0, text)
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_HOST)
        self.assertFalse(result.outcome.is_camera_answer)
        self.assertIn("the camera was not asked", result.detail.lower())

    def test_host_abort_for_a_different_value_is_not_claimed(self):
        """
        The abort line carries only the rejected value, so it is matched on that
        value — and only when it is the value we asked for. Claiming someone else's
        abort would be the F020 mistake inverted.
        """
        text = fixture("exp-19-baseline-20261106-231749/10-drive-debug.txt")
        result = classify_write(CAPTURE_MODE, "Burst", 0, text)
        self.assertNotEqual(result.outcome, Outcome.REFUSED_BY_HOST)


class TestNothingEstablished(unittest.TestCase):
    def test_invocation_that_never_ran_is_INVALID(self):
        """
        D044/D045. `timeout 90 xt1-gphoto2 ...` exited 127 because the wrapper was a
        bash function, invisible to `timeout`. The script logged the code on one line
        and branched without consulting it, turning "nothing ran" into a verdict about
        the camera.
        """
        result = classify_write(ISO, "320", 127, "")
        self.assertEqual(result.outcome, Outcome.INVALID)
        self.assertIn("command not found", result.detail)

    def test_no_device_on_the_bus_is_INVALID(self):
        result = classify_write(ISO, "320", 76, "xt1-gphoto2: no Fujifilm device")
        self.assertEqual(result.outcome, Outcome.INVALID)

    def test_lock_busy_is_INVALID(self):
        result = classify_write(ISO, "320", 75, "xt1-gphoto2: camera lock busy")
        self.assertEqual(result.outcome, Outcome.INVALID)

    def test_timeout_is_INVALID(self):
        self.assertEqual(
            classify_write(ISO, "320", 124, "").outcome, Outcome.INVALID
        )

    def test_wrong_device_is_INVALID_not_a_camera_answer(self):
        """
        D047. A Ventoy stick with a DCIM folder answered a whole session this way, and
        it reads exactly like the MTP(PTP) storage profile — i.e. like the owner
        having left the camera in the wrong menu mode.
        """
        text = "*** Error ***\nThis camera does not provide any configuration options.\n"
        result = classify_write(ISO, "320", 1, text)
        self.assertEqual(result.outcome, Outcome.INVALID)
        self.assertIn("not this camera", result.detail)

    def test_readback_unavailable_is_UNVERIFIED(self):
        """
        A failed set makes the following get print "Property 'iso' not found." No
        value came back, so the value is unknown — not success, not refusal.
        """
        text = (
            "*** Error ***\nProperty 'iso' not found.\n"
            "*** Error ***\nFailed to set new configuration value 320 for "
            "configuration entry iso.\n"
        )
        result = classify_write(ISO, "320", 1, text)
        self.assertEqual(result.outcome, Outcome.UNVERIFIED)

    def test_no_readback_block_at_all_is_UNVERIFIED(self):
        result = classify_write(ISO, "320", 0, "")
        self.assertEqual(result.outcome, Outcome.UNVERIFIED)

    def test_null_readback_is_UNVERIFIED(self):
        """
        The camera answering "(null)" is not a value to compare against. Comparing
        the literal string would produce a confident MISMATCH out of a property the
        camera has no answer for.
        """
        text = "Label: ISO Speed\nCurrent: (null)\nEND\n"
        self.assertEqual(
            classify_write(ISO, "320", 0, text).outcome, Outcome.UNVERIFIED
        )

    def test_unattributed_failure_with_unchanged_value_is_UNATTRIBUTED(self):
        """
        gphoto2's "Failed to set new configuration value X for configuration entry Y."
        names neither machine (D049). With no camera code and no host abort signature,
        the honest answer is that we do not know who refused.
        """
        text = (
            "*** Error ***\nFailed to set new configuration value 320 for "
            "configuration entry iso.\nLabel: ISO Speed\nCurrent: 1600\nEND\n"
        )
        result = classify_write(ISO, "320", 1, text)
        self.assertEqual(result.outcome, Outcome.UNATTRIBUTED)
        self.assertFalse(result.outcome.is_camera_answer)


class TestBarred(unittest.TestCase):
    def test_barred_property_is_refused_before_anything_runs(self):
        """
        D017. Mirrors tools/ff80-guard.sh: the check happens before the tool starts,
        so a mistake cannot reach the camera rather than being caught afterwards.
        """
        result = classify_write(SET_USB_MODE, "MTP", 0, "Label: SetUSBMode\nCurrent: MTP\nEND\n")
        self.assertEqual(result.outcome, Outcome.BARRED)
        self.assertIn("D017", result.detail)

    def test_barred_beats_even_a_convincing_success(self):
        """A barred property must not be reported CONFIRMED on any evidence."""
        text = "Label: SetUSBMode\nCurrent: MTP\nEND\n"
        self.assertFalse(classify_write(SET_USB_MODE, "MTP", 0, text).ok)


class TestValueAgreement(unittest.TestCase):
    def test_integer_formatting_differences_agree(self):
        text = "Label: HighLightTone\nCurrent: 0\nEND\n"
        from xt1bridge.properties import HIGHLIGHT_TONE

        self.assertEqual(
            classify_write(HIGHLIGHT_TONE, "00", 0, text).outcome, Outcome.CONFIRMED
        )

    def test_different_values_do_not_agree(self):
        """
        The NoiseReduction case in miniature: wrote 0, camera is at something else.
        Must be MISMATCH, never a success.
        """
        text = "Label: ISO Speed\nCurrent: 1600\nEND\n"
        self.assertEqual(
            classify_write(ISO, "320", 0, text).outcome, Outcome.MISMATCH
        )

    def test_string_values_compare_exactly(self):
        from xt1bridge.properties import FILM_SIMULATION

        text = "Label: Film Simulation\nCurrent: Classic Chrome\nEND\n"
        self.assertEqual(
            classify_write(FILM_SIMULATION, "Classic Chrome", 0, text).outcome,
            Outcome.CONFIRMED,
        )
        self.assertEqual(
            classify_write(FILM_SIMULATION, "Classic", 0, text).outcome,
            Outcome.MISMATCH,
        )


if __name__ == "__main__":
    unittest.main()
