"""
Registry tests. Mostly guards against the registry drifting away from the capability
matrix, plus the one piece of real arithmetic in the package.
"""

import unittest

import fixtures  # noqa: F401
from xt1bridge.properties import (
    CAPTURE_MODE,
    HIGHLIGHT_TONE,
    ISO,
    NOISE_REDUCTION,
    REGISTRY,
    SET_USB_MODE,
    SHADOW_TONE,
    spec_for,
    to_wire,
)


class TestRegistry(unittest.TestCase):
    def test_unknown_key_raises_with_an_explanation(self):
        """
        D016: writing an invented key name produces an error indistinguishable from a
        camera refusal, so the error has to happen here instead.
        """
        with self.assertRaises(KeyError) as ctx:
            spec_for("noisereduction")  # a plausible invented name
        self.assertIn("D016", str(ctx.exception))

    def test_recipe_properties_use_raw_paths_not_invented_names(self):
        """
        Six of the eight recipe parameters have no named gphoto2 key and answer only
        to /main/other/<code> (D016).
        """
        for spec in (HIGHLIGHT_TONE, SHADOW_TONE, NOISE_REDUCTION):
            self.assertTrue(
                spec.key.startswith("/main/other/"), msg=f"{spec.name}: {spec.key}"
            )

    def test_keys_match_their_ptp_codes_for_raw_paths(self):
        """A raw path encodes the PTP code; a typo in either is a silent wrong target."""
        for key, spec in REGISTRY.items():
            if key.startswith("/main/other/"):
                self.assertEqual(
                    key, f"/main/other/{spec.ptp_code:04x}", msg=spec.name
                )

    def test_drive_is_unknown_not_disproved(self):
        """
        F020/F021/D043/D049. A Disproved label resting on withdrawn reasoning is
        worse than an Unknown one, because it stops anyone looking again.
        """
        self.assertEqual(CAPTURE_MODE.writable, "unknown")

    def test_iso_is_confirmed(self):
        self.assertEqual(ISO.writable, "confirmed")

    def test_set_usb_mode_is_the_only_barred_property(self):
        barred = [s.key for s in REGISTRY.values() if s.is_barred]
        self.assertEqual(barred, [SET_USB_MODE.key])


class TestScaleConversion(unittest.TestCase):
    def test_ui_values_scale_by_ten(self):
        """
        The camera takes ±20 in steps of 10 and displays ±2; the directive's §6 recipe
        schema uses the displayed value.
        """
        self.assertEqual(to_wire(HIGHLIGHT_TONE, 1), 10)
        self.assertEqual(to_wire(SHADOW_TONE, -2), -20)
        self.assertEqual(to_wire(HIGHLIGHT_TONE, 0), 0)

    def test_noise_reduction_refuses_conversion(self):
        """
        The trap the capability matrix warned about, now enforced in code.

        Writing 0 to 0xD01C produced "+2 (strong)" in EXIF where a steps-of-10 scale
        predicts "0 (normal)", and the camera's own enumeration is five members in
        steps of 4096. Converting a UI value here does not raise an error — it
        silently applies strong noise reduction to a recipe asking for low, which is
        exactly what directive §3.3 forbids. So it raises instead.
        """
        with self.assertRaises(ValueError) as ctx:
            to_wire(NOISE_REDUCTION, -2)
        self.assertIn("no established UI-to-wire mapping", str(ctx.exception))

    def test_the_inferred_mapping_is_documented_but_not_used(self):
        """
        Two anchors agree on a descending mapping (0 -> +2 strong, 8192 -> 0 normal),
        and 4096 / 12288 have never been written. That is Inferred, so it lives in the
        note and not in the arithmetic.
        """
        self.assertIsNone(NOISE_REDUCTION.ui_scale)
        self.assertIn("4096", NOISE_REDUCTION.note)
        self.assertIn("Inferred", NOISE_REDUCTION.note)


if __name__ == "__main__":
    unittest.main()
