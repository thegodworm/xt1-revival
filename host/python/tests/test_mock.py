"""
Mock backend tests, and through it the `CameraBackend` contract.

The mock is seeded with this body's recorded state, so these double as tests that the
interface behaves sanely against the camera's real quirks — a session-scoped ISO, a
one-member drive enumeration, a host-side refusal that never reaches the camera.
"""

import unittest

import fixtures  # noqa: F401  (puts the package on sys.path)
from xt1bridge.mock import ISO_CHOICES_20261105, ISO_CHOICES_20261106, MockBackend
from xt1bridge.outcomes import Outcome, WriteNotConfirmed
from xt1bridge.properties import (
    CAPTURE_MODE,
    EXPOSURE_PROGRAM,
    ISO,
    SET_USB_MODE,
    SHUTTER_COUNT,
)


class TestConnection(unittest.TestCase):
    def test_absent_camera_returns_False_rather_than_raising(self):
        """
        On this body absence is the common case, not an exception: it re-enumerates
        every few minutes in PTP mode (D020), and as of 2026-11-08 it has not
        enumerated for 13 hours.
        """
        cam = MockBackend(present=False)
        self.assertFalse(cam.connect())
        self.assertFalse(cam.connected)
        self.assertIsNone(cam.get_camera_state())

    def test_reads_return_None_when_disconnected(self):
        cam = MockBackend()
        self.assertIsNone(cam.get_property(ISO))
        self.assertIsNone(cam.get_iso())

    def test_write_while_disconnected_is_INVALID_not_a_failure(self):
        cam = MockBackend()
        result = cam.set_iso("400")
        self.assertEqual(result.outcome, Outcome.INVALID)
        self.assertFalse(result.outcome.is_camera_answer)

    def test_context_manager_connects_and_releases(self):
        with MockBackend() as cam:
            self.assertTrue(cam.connected)
        self.assertFalse(cam.connected)


class TestReads(unittest.TestCase):
    def setUp(self):
        self.cam = MockBackend()
        self.cam.connect()

    def test_state_reports_the_tether_profile_from_the_camera(self):
        """D050: the mode has to come from the camera's own profile size."""
        state = self.cam.get_camera_state()
        self.assertEqual(state.tether_profile, "PC SHOOT FIXED")
        self.assertTrue(state.control_surface_live)

    def test_mtp_profile_is_recognised_and_not_control_live(self):
        """
        D009: four properties means MTP(PTP), and no writability verdict may be drawn
        from that mode at all.
        """
        cam = MockBackend(profile_size=4)
        cam.connect()
        state = cam.get_camera_state()
        self.assertEqual(state.tether_profile, "MTP(PTP)")
        self.assertFalse(state.control_surface_live)

    def test_an_unrecognised_profile_size_is_not_guessed_at(self):
        cam = MockBackend(profile_size=30)
        cam.connect()
        self.assertIn("unrecognised", cam.get_camera_state().tether_profile)

    def test_shutter_count_is_an_int_or_None(self):
        self.assertEqual(self.cam.get_shutter_count(), 48859)
        MockBackend_disconnected = MockBackend()
        self.assertIsNone(MockBackend_disconnected.get_shutter_count())

    def test_enumeration_comes_from_the_camera_not_the_code(self):
        """
        D043. Two recorded sessions, two different ISO enumerations. Nothing in the
        bridge may hard-code either.
        """
        a = MockBackend(iso_choices=ISO_CHOICES_20261105)
        a.connect()
        b = MockBackend(iso_choices=ISO_CHOICES_20261106)
        b.connect()
        self.assertEqual(len(a.enumerate_property(ISO)), 17)
        self.assertEqual(len(b.enumerate_property(ISO)), 21)
        self.assertNotEqual(a.enumerate_property(ISO), b.enumerate_property(ISO))


class TestWrites(unittest.TestCase):
    def setUp(self):
        self.cam = MockBackend()
        self.cam.connect()

    def test_a_write_in_the_enumeration_is_CONFIRMED_by_readback(self):
        result = self.cam.set_iso("400")
        self.assertEqual(result.outcome, Outcome.CONFIRMED)
        self.assertEqual(result.observed, "400")
        self.assertEqual(self.cam.get_iso(), "400")

    def test_written_iso_does_not_survive_the_session(self):
        """
        F005. This is why the deliverable is "camera plus attached controller" and
        not "repaired camera" — and why code that caches a written value and trusts
        it across a reconnect is wrong.
        """
        self.cam.set_iso("400").assert_confirmed()
        self.cam.disconnect()
        self.cam.connect()
        self.assertEqual(self.cam.get_iso(), "1600")

    def test_drive_write_is_refused_by_the_host_not_the_camera(self):
        """
        F020/F021. The single most important thing for a caller to get right about
        objective #2: this is Unknown, not Disproved — the camera has never been asked.
        """
        result = self.cam.set_drive_mode("Single")
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_HOST)
        self.assertFalse(result.outcome.is_camera_answer)

    def test_drive_mode_read_still_works(self):
        """Objective #2 is unwritable through this transport, not unreadable."""
        self.assertEqual(self.cam.get_drive_mode(), "Self-timer")

    def test_readonly_property_refusal_is_attributed_to_the_camera(self):
        result = self.cam.set_property(SHUTTER_COUNT, "0")
        self.assertEqual(result.outcome, Outcome.REFUSED_BY_CAMERA)

    def test_barred_property_is_never_attempted(self):
        result = self.cam.set_property(SET_USB_MODE, "MTP")
        self.assertEqual(result.outcome, Outcome.BARRED)
        self.assertIn("D017", result.detail)

    def test_assert_confirmed_raises_on_anything_else(self):
        """
        Directive §3.3: the controller must never display a setting as changed until
        the camera confirms it. This is the hook for that.
        """
        with self.assertRaises(WriteNotConfirmed):
            self.cam.set_drive_mode("Single").assert_confirmed()

    def test_named_settings_round_trip(self):
        self.cam.set_white_balance("Daylight").assert_confirmed()
        self.assertEqual(self.cam.get_white_balance(), "Daylight")
        self.cam.set_film_simulation("Classic Chrome").assert_confirmed()
        self.assertEqual(self.cam.get_film_simulation(), "Classic Chrome")
        self.cam.set_property(EXPOSURE_PROGRAM, "A").assert_confirmed()

    def test_repeated_writes_are_stable(self):
        """Milestone 02 acceptance: reliable operation across repeated commands."""
        for value in ("400", "800", "1600", "400", "6400"):
            result = self.cam.set_iso(value)
            self.assertEqual(result.outcome, Outcome.CONFIRMED, msg=value)
            self.assertEqual(self.cam.get_iso(), value)


class TestWitness(unittest.TestCase):
    def test_capture_advances_the_shutter_counter(self):
        """D021/D042: an increment is an actuation; a claim is not."""
        cam = MockBackend()
        cam.connect()
        before = cam.get_shutter_count()
        self.assertTrue(cam.trigger_capture())
        self.assertEqual(cam.get_shutter_count(), before + 1)


if __name__ == "__main__":
    unittest.main()
