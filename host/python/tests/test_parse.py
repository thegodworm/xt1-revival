"""
Parser tests, against logs this camera actually produced.

No synthetic gphoto2 output except where a case is called out as synthetic. The point
of testing against the real files is that gphoto2's output varies in ways nobody would
think to invent — three different block terminators, labels that repeat, a property
that answers "(null)".
"""

import unittest

from fixtures import fixture
from xt1bridge.parse import (
    ErrorKind,
    index_by_path,
    parse_config_blocks,
    parse_config_entries,
    parse_config_paths,
    parse_errors,
    parse_int,
)


class TestConfigBlocks(unittest.TestCase):
    def test_blocks_terminated_by_END(self):
        """Full --get-config output. exp-10 .../02-slow.txt"""
        text = fixture("exp-10-unblock-20261105-113932/02-slow.txt")
        blocks = parse_config_blocks(text)
        self.assertIn("ISO Speed", blocks)
        self.assertIn("Shutter Speed", blocks)

    def test_blocks_with_no_END_at_all(self):
        """
        Filtered output: Label/Current pairs, no END, no Type, no Choice.

        A parser that required END would return nothing here — an empty parse that
        reads exactly like a camera which answered nothing.
        """
        text = fixture("exp-09-autoiso-113414/01-slow.txt")
        blocks = parse_config_blocks(text)
        self.assertEqual(blocks["ISO Speed"].current, "1600")
        self.assertEqual(blocks["Shutter Speed"].current, "1/125")
        self.assertEqual(blocks["ISO Speed"].choices, ())

    def test_null_becomes_None_not_the_string(self):
        """
        F-Number on a manual adapted lens. logs/exp-18-.../state-before.txt:14

        Storing "(null)" as a value would let a caller compare it to a requested value
        and get a confident mismatch out of a property the camera has no answer for.
        """
        text = fixture("state-before.txt", root="logs")
        blocks = parse_config_blocks(text)
        self.assertIsNone(blocks["F-Number"].current)
        self.assertFalse(blocks["F-Number"].answered)

    def test_later_block_wins(self):
        """
        D027: the read that postdates the write is the admissible one.

        Synthetic, because no single recorded invocation happens to print one label
        twice with different values — but set-then-get restores do, and this is the
        ordering they rely on.
        """
        text = "Label: ISO Speed\nCurrent: 1600\nEND\nLabel: ISO Speed\nCurrent: 320\nEND\n"
        self.assertEqual(parse_config_blocks(text)["ISO Speed"].current, "320")

    def test_empty_string_is_a_value_but_null_is_not(self):
        """Comment and Copyright are TEXT properties whose real value may be empty."""
        text = "Label: Comment\nType: TEXT\nCurrent: \nEND\n"
        entry = parse_config_blocks(text)["Comment"]
        self.assertEqual(entry.current, "")
        self.assertTrue(entry.answered)


class TestPathIndexing(unittest.TestCase):
    """
    --list-all-config prints a /main/... path before each block, and that is the only
    unambiguous identifier in the output.
    """

    def setUp(self):
        self.text = fixture("exp-19-baseline-20261106-231749/02-listall.txt")

    def test_labels_are_not_unique_in_a_full_dump(self):
        """
        `Film Simulation` appears twice: once under a named key and once as the raw
        /main/other/d001 entry. Label indexing alone cannot tell them apart, which is
        why PropertyValue carries a path.
        """
        entries = parse_config_entries(self.text)
        labels = [e.label for e in entries]
        self.assertGreater(labels.count("Film Simulation"), 1)

    def test_path_index_is_unique(self):
        by_path = index_by_path(self.text)
        self.assertIn("/main/other/d01c", by_path)
        self.assertIn("/main/capturesettings/capturemode", by_path)
        self.assertEqual(by_path["/main/other/d320"].label, "HighLightTone")

    def test_path_line_does_not_leak_into_previous_block(self):
        """
        A path introduces the *next* block. If it were absorbed into the open one,
        every entry's path would be off by one and every lookup would return a
        neighbour's value — a wrong answer that looks completely normal.
        """
        by_path = index_by_path(self.text)
        self.assertEqual(by_path["/main/other/5015"].label, "Sharpness")
        self.assertEqual(by_path["/main/other/d100"].label, "Comment")

    def test_noise_reduction_enumeration_is_not_the_steps_of_ten_scale(self):
        """
        The open question in the capability matrix: 0xD01C's scale.

        The camera enumerates five members in steps of 4096 — not ±20 in steps of 10
        like the other recipe parameters. This is the camera's own answer, so it is
        Observed; the UI mapping inferred from it is in properties.NOISE_REDUCTION and
        is deliberately NOT used for conversion.
        """
        by_path = index_by_path(self.text)
        nr = by_path["/main/other/d01c"]
        self.assertEqual(nr.choices, ("0", "4096", "8192", "12288", "16384"))
        self.assertEqual(nr.current, "8192")
        self.assertEqual(nr.widget_type, "MENU")

    def test_capturemode_enumerated_one_member(self):
        """
        D043: a one-member enumeration is evidence about the body's state, not about
        the property being unreachable. The bridge must not read it as a verdict.
        """
        by_path = index_by_path(self.text)
        self.assertEqual(
            by_path["/main/capturesettings/capturemode"].choices, ("Self-timer",)
        )


class TestConfigPaths(unittest.TestCase):
    def test_list_config_paths(self):
        """
        Profile size is how PC CONNECTION MODE is established from the camera (D050).
        """
        text = fixture("exp02-list-config-mtp.txt")
        paths = parse_config_paths(text)
        self.assertTrue(all(p.startswith("/main/") for p in paths))
        # The MTP(PTP) profile. Four device properties plus actions and status.
        self.assertLess(len(paths), 20)

    def test_banner_lines_are_not_mistaken_for_paths(self):
        text = "xt1-env ready\n  camera : Fujifilm X-T1\n/main/other/d001\n"
        self.assertEqual(parse_config_paths(text), ["/main/other/d001"])


class TestErrors(unittest.TestCase):
    def test_camera_raised_code_is_parsed_with_both_codes(self):
        """
        "The property 'Priority Mode' / 0xd207 was not set (0x2019: PTP Device Busy)"

        0x2019 is a code the camera itself raised, which is the only thing that
        licenses attributing a refusal to the camera (D049).
        """
        text = fixture("exp-09-autoiso-113414/01-slow.txt")
        errors = parse_errors(text)
        refusals = [e for e in errors if e.kind is ErrorKind.CAMERA_REFUSED]
        self.assertTrue(refusals)
        first = refusals[0]
        self.assertEqual(first.label, "Priority Mode")
        self.assertEqual(first.ptp_code, 0xD207)
        self.assertEqual(first.response_code, 0x2019)

    def test_unattributed_set_failure_names_neither_machine(self):
        text = fixture("exp-09-autoiso-113414/01-slow.txt")
        errors = parse_errors(text)
        unattributed = [
            e for e in errors if e.kind is ErrorKind.SET_FAILED_UNATTRIBUTED
        ]
        self.assertTrue(unattributed)
        self.assertEqual(unattributed[0].config_key, "prioritymode")
        self.assertEqual(unattributed[0].value, "USB")

    def test_host_side_abort_signature(self):
        """
        F020's signature, from a real --debug trace. libgphoto2 checked the value
        against its own copy of the enumeration and never transacted.
        """
        text = fixture("exp-19-baseline-20261106-231749/10-drive-debug.txt")
        errors = parse_errors(text)
        aborts = [e for e in errors if e.kind is ErrorKind.HOST_ABORTED]
        self.assertTrue(aborts)
        self.assertEqual(aborts[0].value, "Single")

    def test_property_not_found_is_its_own_kind(self):
        """
        A failed --set-config makes the following --get-config print this instead of a
        value. It means the read-back is unavailable, which is neither success nor
        refusal.
        """
        text = fixture("exp-07-rearm-20261105-112809/attempt-1.txt")
        kinds = {e.kind for e in parse_errors(text)}
        self.assertIn(ErrorKind.PROPERTY_NOT_FOUND, kinds)

    def test_wrong_device_signature(self):
        """D047: a USB stick correctly reporting it has no settings."""
        text = "*** Error ***\nThis camera does not provide any configuration options.\n"
        errors = parse_errors(text)
        self.assertEqual(errors[0].kind, ErrorKind.WRONG_DEVICE)

    def test_error_banner_alone_produces_nothing(self):
        """'*** Error ***' with no message carries no information and must not parse."""
        self.assertEqual(parse_errors("*** Error ***\n*** Error ***\n"), [])


class TestErrorAttribution(unittest.TestCase):
    def test_error_about_one_property_is_not_about_another(self):
        """
        The 2026-11-05 11:22:48 lesson. One invocation refused `prioritymode` and
        landed `iso`; reading "were there any errors?" called the whole session failed.
        """
        text = fixture("exp-09-autoiso-113414/01-slow.txt")
        errors = parse_errors(text)
        about_iso = [
            e
            for e in errors
            if e.concerns(key="iso", label="ISO Speed", ptp_code=0x500F)
        ]
        self.assertEqual(about_iso, [])

        about_shutter = [
            e
            for e in errors
            if e.concerns(key="shutterspeed", label="Shutter Speed", ptp_code=0x500D)
        ]
        self.assertTrue(about_shutter)


class TestParseInt(unittest.TestCase):
    def test_none_in_none_out(self):
        """
        An unreadable shutter counter must become None, not raise and not zero. A
        witness that throws takes the verdict with it (D042).
        """
        self.assertIsNone(parse_int(None))
        self.assertIsNone(parse_int("(null)"))
        self.assertIsNone(parse_int(""))

    def test_extracts_the_number(self):
        self.assertEqual(parse_int("48859"), 48859)
        self.assertEqual(parse_int(" 48859 "), 48859)


if __name__ == "__main__":
    unittest.main()
