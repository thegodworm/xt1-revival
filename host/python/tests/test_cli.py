"""
CLI exit-code tests.

These exist because of D035. The shell equivalent of this interface reported exit 0 for
every invocation — including eight consecutive access failures — by reading the wrong
element of PIPESTATUS. The experiment scripts will branch on these codes, so a code
that does not mean what it says is a verdict generator.

The one invariant worth stating: **0 is reachable only from Outcome.CONFIRMED.** There
is no exit code meaning "probably fine".
"""

import io
import unittest
from contextlib import redirect_stdout

import fixtures  # noqa: F401
from xt1bridge import cli
from xt1bridge.outcomes import Outcome


def run(argv):
    """Run the CLI, returning (exit_code, stdout)."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(argv)
    return code, buffer.getvalue()


class TestExitCodeMapping(unittest.TestCase):
    def test_every_outcome_has_an_exit_code(self):
        """A new Outcome member must not silently fall through to a KeyError."""
        for outcome in Outcome:
            self.assertIn(outcome, cli._EXIT_FOR, msg=str(outcome))

    def test_zero_is_reachable_only_from_CONFIRMED(self):
        zero = [o for o, code in cli._EXIT_FOR.items() if code == cli.EXIT_OK]
        self.assertEqual(zero, [Outcome.CONFIRMED])

    def test_nothing_established_outcomes_share_a_code(self):
        """
        INVALID, UNVERIFIED and UNATTRIBUTED are all "no result", and a caller that
        only checks for zero must not be able to mistake any of them for a refusal
        it can act on.
        """
        for outcome in (Outcome.INVALID, Outcome.UNVERIFIED, Outcome.UNATTRIBUTED):
            self.assertEqual(cli._EXIT_FOR[outcome], cli.EXIT_NOTHING_ESTABLISHED)


class TestCommands(unittest.TestCase):
    def test_status_against_the_mock(self):
        code, out = run(["--mock", "status"])
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("PC SHOOT FIXED", out)
        self.assertIn("48859", out)

    def test_confirmed_write_exits_zero(self):
        code, out = run(["--mock", "set", "iso", "400"])
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("CONFIRMED", out)

    def test_host_refusal_exits_three_and_says_the_camera_was_not_asked(self):
        code, out = run(["--mock", "set", "capturemode", "Single"])
        self.assertEqual(code, cli.EXIT_HOST_REFUSED)
        self.assertIn("NOT asked", out)

    def test_barred_write_exits_five(self):
        code, out = run(["--mock", "set", "/main/other/d15d", "MTP"])
        self.assertEqual(code, cli.EXIT_BARRED)
        self.assertIn("BARRED", out)

    def test_write_refused_when_the_control_surface_is_closed(self):
        """
        D009. A result taken in MTP(PTP) says nothing about the camera, so the CLI
        declines rather than producing one. Patched rather than mocked at the
        argparse level because --mock always builds a FIXED-profile backend.
        """
        from xt1bridge.mock import MockBackend

        original = cli._backend
        cli._backend = lambda args: MockBackend(profile_size=4)
        try:
            code, out = run(["--mock", "set", "iso", "400"])
        finally:
            cli._backend = original
        self.assertEqual(code, cli.EXIT_HOST_REFUSED)
        self.assertIn("NOT open", out)
        self.assertIn("Refusing to write", out)

    def test_force_mode_overrides_the_surface_check(self):
        from xt1bridge.mock import MockBackend

        original = cli._backend
        cli._backend = lambda args: MockBackend(profile_size=4)
        try:
            code, out = run(["--mock", "set", "iso", "400", "--force-mode"])
        finally:
            cli._backend = original
        self.assertEqual(code, cli.EXIT_OK)

    def test_unknown_property_is_a_usage_error(self):
        code, _ = run(["--mock", "set", "noisereduction", "-2"])
        self.assertEqual(code, cli.EXIT_USAGE)

    def test_props_lists_the_registry(self):
        code, out = run(["--mock", "props"])
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("BARRED", out)
        self.assertIn("0xd201", out)


class TestRealBackendWithNoCamera(unittest.TestCase):
    """
    The condition as of 2026-11-08: no camera on the bus. This is the path the owner
    will actually hit, so it is tested rather than assumed.
    """

    def test_status_reports_absence_without_claiming_anything(self):
        from xt1bridge.gphoto2_cli import camera_on_bus

        if camera_on_bus():
            self.skipTest("a Fujifilm device IS on the bus; this test needs absence")
        code, out = run(["status"])
        self.assertEqual(code, cli.EXIT_NOTHING_ESTABLISHED)
        self.assertIn("NOT ON THE BUS", out)
        self.assertIn("Nothing was sent", out)

    def test_write_is_not_attempted_and_is_not_a_negative(self):
        from xt1bridge.gphoto2_cli import GPhoto2CliBackend, camera_on_bus
        from xt1bridge.properties import ISO

        if camera_on_bus():
            self.skipTest("a Fujifilm device IS on the bus; this test needs absence")
        result = GPhoto2CliBackend().set_property(ISO, "400")
        self.assertEqual(result.outcome, Outcome.INVALID)
        self.assertFalse(result.outcome.is_camera_answer)
        self.assertIn("nothing was sent", result.detail)

    def test_a_parse_error_does_not_exit_in_the_cameras_range(self):
        """
        D065. argparse exits 2 by default, and 2 is documented here as *the camera
        refused — it answered, with a PTP response code*. So a typo in a shell
        script's invocation claimed a camera answer from a process that never opened
        a session: the D045 error class, which is what produced the retracted verdict
        of 2026-11-06.
        """
        for argv in (["bogus"], ["set", "iso"], ["status", "extra"], ["recipe"]):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as caught:
                    with redirect_stdout(io.StringIO()):
                        cli.build_parser().parse_args(argv)
                self.assertEqual(caught.exception.code, cli.EXIT_USAGE)
                self.assertNotEqual(caught.exception.code, cli.EXIT_CAMERA_REFUSED)

    def test_recipe_read_only_commands_do_not_print_the_handback(self):
        """
        `recipe list` reads files and never opens a session. Printing the hand-back
        reminder after a command that did not touch the camera trains the owner to
        ignore it.
        """
        _code, out = run(["recipe", "list"])
        self.assertNotIn("D053", out)

    def test_handback_reminder_is_printed_even_on_an_early_exit(self):
        """
        D053. The early exits need it most: the body has been in PC SHOOT FIXED since
        2026-11-04, which is a candidate cause of the stuck release the owner
        reported, and a script that bails early is exactly when it gets forgotten.
        """
        _code, out = run(["status"])
        self.assertIn("MTP(PTP)", out)
        self.assertIn("D053", out)


if __name__ == "__main__":
    unittest.main()
