"""Tests for the pure PTP codec.

The fixtures that matter are REAL BYTES OFF THIS CAMERA, lifted from the libgphoto2
debug hexdumps in protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/. A codec tested
only against bytes I invented would agree with my own misreading of the spec; a codec
tested against what the X-T1 actually sent cannot.
"""

from __future__ import annotations

import struct
import unittest

from xt1bridge import ptp


# --------------------------------------------------------------------- real fixtures

# GetDevicePropDesc(0xD201) data phase, 2026-11-06 23:17, Fujifilm X-T1 firmware 5.52.
# Source: 10-drive-debug.txt line 1012-1013, "Read 26 = 0x1a out of 1024 bytes".
#
#   1a 00 00 00  02 00  14 10  08 00 00 00   container: 26 bytes, DATA, 0x1014, txn 8
#   01 d2        property 0xd201 (Fuji ReleaseMode / DRIVE)
#   04 00        datatype UINT16
#   01           get/set = 1  -> the CAMERA says READ-WRITE
#   04 00        factory default 4
#   04 00        current 4
#   02           form = ENUM
#   01 00        one value
#   04 00        ... and that value is 4
D201_DESC_CONTAINER = bytes.fromhex(
    "1a000000" "0200" "1410" "08000000"
    "01d2" "0400" "01" "0400" "0400" "02" "0100" "0400"
)
D201_DESC_PAYLOAD = D201_DESC_CONTAINER[12:]

# The response container that followed it: 12 bytes, RESPONSE, 0x2001 OK, txn 8.
D201_RESPONSE = bytes.fromhex("0c000000" "0300" "0120" "08000000")

# SetDevicePropValue(0xD207 = 2) as libgphoto2 sent it in the same session — request
# container then data container. Used to pin the wire format of a write, because this
# project's one job here is to emit a byte-correct write for 0xD201.
D207_SET_REQUEST = bytes.fromhex("10000000" "0100" "1610" "03000000" "07d20000")
D207_SET_DATA = bytes.fromhex("0e000000" "0200" "1610" "03000000" "0200")


class TestContainerFraming(unittest.TestCase):
    def test_parses_the_real_d201_descriptor_container(self):
        c = ptp.parse_container(D201_DESC_CONTAINER)
        self.assertEqual(c.length, 26)
        self.assertEqual(c.ctype, ptp.TYPE_DATA)
        self.assertEqual(c.code, ptp.OP_GET_DEVICE_PROP_DESC)
        self.assertEqual(c.transaction_id, 8)
        self.assertEqual(c.payload, D201_DESC_PAYLOAD)

    def test_parses_the_real_ok_response(self):
        c = ptp.parse_container(D201_RESPONSE)
        self.assertEqual(c.ctype, ptp.TYPE_RESPONSE)
        self.assertEqual(c.code, ptp.RC_OK)
        self.assertEqual(c.transaction_id, 8)
        self.assertEqual(c.payload, b"")

    def test_our_command_framing_is_byte_identical_to_libgphoto2s(self):
        """The strongest check available without a camera.

        libgphoto2 is a mature PTP implementation and it wrote these exact 16 bytes to
        this exact body. If our encoder disagrees by one byte, the write this module
        exists to send is malformed, and the camera's reply would be a statement about
        our bug rather than about DRIVE.
        """
        ours = ptp.pack_command(ptp.OP_SET_DEVICE_PROP_VALUE, 3, [ptp.DPC_FUJI_PRIORITY_MODE])
        self.assertEqual(ours, D207_SET_REQUEST, "command container differs from libgphoto2's")

    def test_our_data_framing_is_byte_identical_to_libgphoto2s(self):
        payload = ptp.encode_value(2, ptp.DT_UINT16)
        ours = ptp.pack_container(ptp.TYPE_DATA, ptp.OP_SET_DEVICE_PROP_VALUE, 3, payload)
        self.assertEqual(ours, D207_SET_DATA, "data container differs from libgphoto2's")

    def test_round_trip(self):
        packed = ptp.pack_command(ptp.OP_OPEN_SESSION, 1, [1])
        c = ptp.parse_container(packed)
        self.assertEqual(c.code, ptp.OP_OPEN_SESSION)
        self.assertEqual(c.params, [1])

    def test_more_than_five_params_refused(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.pack_command(ptp.OP_GET_DEVICE_INFO, 1, [1, 2, 3, 4, 5, 6])

    def test_short_buffer_is_fatal_not_tolerated(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.parse_container(b"\x0c\x00\x00\x00\x03\x00")

    def test_declared_length_beyond_buffer_is_fatal(self):
        """An incomplete transfer must not become a parsed container.

        This is the protocol-layer form of the mistake behind three retracted verdicts:
        a truncated read that parses into a plausible structure is indistinguishable
        from a complete one, so it has to fail loudly.
        """
        truncated = D201_DESC_CONTAINER[:20]
        with self.assertRaises(ptp.PTPCodecError) as cm:
            ptp.parse_container(truncated)
        self.assertIn("did not complete", str(cm.exception))

    def test_declared_length_below_header_is_fatal(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.parse_container(struct.pack("<IHHI", 4, 3, 0x2001, 1))


class TestPropDescParsing(unittest.TestCase):
    def setUp(self):
        self.desc = ptp.parse_prop_desc(D201_DESC_PAYLOAD)

    def test_the_cameras_own_answer_about_drive(self):
        d = self.desc
        self.assertEqual(d.code, ptp.DPC_FUJI_RELEASE_MODE)
        self.assertEqual(d.datatype, ptp.DT_UINT16)
        self.assertTrue(d.writable, "the camera flagged 0xD201 READ-WRITE")
        self.assertEqual(d.current, 4)
        self.assertEqual(d.factory_default, 4)
        self.assertEqual(d.form, ptp.FORM_ENUM)

    def test_the_enumeration_holds_exactly_one_value_and_it_is_the_current_one(self):
        """This is the whole shape of objective #2's problem, in four bytes.

        One legal value, equal to the current value, on a property the camera itself
        calls writable. libgphoto2 compares any requested value against this list,
        finds nothing, and returns without sending anything (F020). So the list is why
        the camera has never been asked — and sending past it is what this module does.
        """
        self.assertEqual(self.desc.enum, [4])
        self.assertEqual(self.desc.current, self.desc.enum[0])

    def test_describe_does_not_crash_and_marks_the_current_value(self):
        text = self.desc.describe()
        self.assertIn("READ-WRITE", text)
        self.assertIn("UINT16", text)
        self.assertIn("<- current", text)

    def test_range_form(self):
        payload = (struct.pack("<HH", 0x5001, ptp.DT_UINT8) + b"\x01"
                   + b"\x64" + b"\x32" + b"\x01"
                   + b"\x00" + b"\x64" + b"\x01")
        d = ptp.parse_prop_desc(payload)
        self.assertEqual(d.form, ptp.FORM_RANGE)
        self.assertEqual((d.minimum, d.maximum, d.step), (0, 100, 1))

    def test_enum_declaring_more_values_than_it_carries_is_fatal(self):
        """A truncated enumeration must not yield a short list.

        F011's lesson: a table walk that stops early produces numbers that are
        internally consistent and wrong. Here a silently-short enumeration would
        under-report what the camera accepts, which would turn into a false
        'the camera only allows one value'.
        """
        payload = (struct.pack("<HH", 0xD201, ptp.DT_UINT16) + b"\x01"
                   + b"\x04\x00" + b"\x04\x00" + b"\x02"
                   + b"\x05\x00" + b"\x04\x00")  # declares 5, carries 1
        with self.assertRaises(ptp.PTPCodecError) as cm:
            ptp.parse_prop_desc(payload)
        self.assertIn("element 1", str(cm.exception))

    def test_descriptor_ending_before_form_flag_is_fatal(self):
        payload = struct.pack("<HH", 0xD201, ptp.DT_UINT16) + b"\x01" + b"\x04\x00" + b"\x04\x00"
        with self.assertRaises(ptp.PTPCodecError):
            ptp.parse_prop_desc(payload)

    def test_unknown_form_flag_still_yields_the_useful_fields(self):
        payload = (struct.pack("<HH", 0xD201, ptp.DT_UINT16) + b"\x01"
                   + b"\x04\x00" + b"\x04\x00" + b"\x7f")
        d = ptp.parse_prop_desc(payload)
        self.assertEqual(d.current, 4)
        self.assertTrue(d.writable)
        self.assertIn("unknown", d.form_name)


class TestValueCodecs(unittest.TestCase):
    def test_scalar_round_trips(self):
        for datatype, value in [
            (ptp.DT_INT8, -5), (ptp.DT_UINT8, 200),
            (ptp.DT_INT16, -3000), (ptp.DT_UINT16, 65000),
            (ptp.DT_INT32, -70000), (ptp.DT_UINT32, 4000000000),
            (ptp.DT_INT64, -(2 ** 40)), (ptp.DT_UINT64, 2 ** 60),
        ]:
            with self.subTest(datatype=ptp.DATATYPE_NAMES[datatype]):
                encoded = ptp.encode_value(value, datatype)
                decoded, offset = ptp.decode_value(encoded, 0, datatype)
                self.assertEqual(decoded, value)
                self.assertEqual(offset, len(encoded))

    def test_128_bit_round_trip(self):
        value = 2 ** 100 + 7
        encoded = ptp.encode_value(value, ptp.DT_UINT128)
        self.assertEqual(len(encoded), 16)
        self.assertEqual(ptp.decode_value(encoded, 0, ptp.DT_UINT128)[0], value)

    def test_out_of_range_is_a_host_side_codec_error(self):
        """Must fail here, not become a malformed data phase.

        A value that cannot be encoded has to be refused by this host with a clear
        reason. Letting it reach the wire would make the camera answer a question about
        our bug, and that answer would then be recorded as the camera's view of DRIVE.
        """
        with self.assertRaises(ptp.PTPCodecError):
            ptp.encode_value(70000, ptp.DT_UINT16)
        with self.assertRaises(ptp.PTPCodecError):
            ptp.encode_value(-1, ptp.DT_UINT16)

    def test_unsupported_datatype_refused_both_directions(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.encode_value(1, 0x1234)
        with self.assertRaises(ptp.PTPCodecError):
            ptp.decode_value(b"\x00\x00", 0, 0x1234)

    def test_truncated_scalar_is_fatal(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.decode_value(b"\x01", 0, ptp.DT_UINT32)

    def test_string_round_trip_and_empty(self):
        self.assertEqual(ptp.decode_string(ptp.encode_string("X-T1"), 0)[0], "X-T1")
        self.assertEqual(ptp.encode_string(""), b"\x00")
        self.assertEqual(ptp.decode_string(b"\x00", 0), ("", 1))

    def test_string_declaring_more_than_it_carries_is_fatal(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.decode_string(b"\x08A\x00B\x00", 0)

    def test_array_count_sanity_limit(self):
        """A corrupt count must not drive an allocation."""
        with self.assertRaises(ptp.PTPCodecError):
            ptp.decode_uint16_array(struct.pack("<I", 0xFFFFFFFF), 0)


class TestDeviceInfo(unittest.TestCase):
    def _build(self, properties: list[int]) -> bytes:
        def arr(values: list[int]) -> bytes:
            return struct.pack("<I", len(values)) + struct.pack("<" + "H" * len(values), *values)
        return (
            struct.pack("<H", 100)
            + struct.pack("<I", 0x0000000E)
            + struct.pack("<H", 100)
            + ptp.encode_string("fujifilm.co.jp: 1.0;")
            + struct.pack("<H", 0)
            + arr([0x1001, 0x1002, 0x1003, 0x1014, 0x1016])
            + arr([0x4002])
            + arr(properties)
            + arr([])
            + arr([0x3801])
            + ptp.encode_string("FUJIFILM")
            + ptp.encode_string("X-T1")
            + ptp.encode_string("5.52")
            + ptp.encode_string("59333130303415111953B03021E39A")
        )

    def test_parses_the_identity_this_body_reports(self):
        info = ptp.parse_device_info(self._build([0x5001, 0xD201]))
        self.assertEqual(info.manufacturer, "FUJIFILM")
        self.assertEqual(info.model, "X-T1")
        self.assertEqual(info.device_version, "5.52")
        self.assertEqual(info.serial_number, "59333130303415111953B03021E39A")
        self.assertEqual(info.vendor_extension_id, 0x0000000E)
        self.assertEqual(info.capture_formats, [])

    def test_supports_property_reads_the_cameras_own_list(self):
        """D006: libgphoto2 appends 60 codes to every Fuji DeviceInfo, 44 of them
        commented 'seen on xt3'. Nothing here goes through libgphoto2, so a False is
        the camera's answer rather than a driver artifact."""
        info = ptp.parse_device_info(self._build([0x5001]))
        self.assertTrue(info.supports_property(0x5001))
        self.assertFalse(info.supports_property(0xD201))

    def test_truncated_device_info_is_fatal(self):
        with self.assertRaises(ptp.PTPCodecError):
            ptp.parse_device_info(self._build([0x5001])[:20])


class TestResponseNames(unittest.TestCase):
    def test_the_codes_this_project_has_actually_seen(self):
        self.assertEqual(ptp.response_name(0x2001), "OK")
        self.assertEqual(ptp.response_name(0x2019), "DeviceBusy")
        self.assertEqual(ptp.response_name(0x200A), "DevicePropNotSupported")

    def test_unknown_codes_are_labelled_not_invented(self):
        self.assertIn("Unknown", ptp.response_name(0x2FFF))
        self.assertIn("VendorExtension", ptp.response_name(0xA001))

    def test_camera_refused_value_set_excludes_busy_and_unsupported(self):
        """DeviceBusy and DevicePropNotSupported are NOT value refusals.

        Both have been seen on this body for reasons unrelated to the value sent —
        DeviceBusy appeared for every property including ones known writable (F015),
        and DevicePropNotSupported is what the MTP(PTP) storage profile answers for
        everything (F004). Folding either into 'the camera rejected this value' would
        manufacture an objective-#2 verdict out of a wedged session or a wrong menu
        setting.
        """
        self.assertNotIn(ptp.RC_DEVICE_BUSY, ptp.CAMERA_REFUSED_VALUE)
        self.assertNotIn(ptp.RC_DEVICE_PROP_NOT_SUPPORTED, ptp.CAMERA_REFUSED_VALUE)
        self.assertIn(ptp.RC_INVALID_DEVICE_PROP_VALUE, ptp.CAMERA_REFUSED_VALUE)


class TestWriteGuard(unittest.TestCase):
    """The allowlist lives in ptp_usb, which imports libusb1 lazily — so these run
    without it installed, which matters because CI for this project is 'whatever
    interpreter is to hand'."""

    def test_allowlist_holds_drive_and_the_control_case(self):
        from xt1bridge import ptp_usb
        self.assertIn(ptp.DPC_FUJI_RELEASE_MODE, ptp_usb.WRITE_ALLOWLIST)
        self.assertIn(ptp.DPC_EXPOSURE_INDEX, ptp_usb.WRITE_ALLOWLIST)

    def test_destructive_codes_are_barred_with_reasons(self):
        from xt1bridge import ptp_usb
        self.assertIn(0x100F, ptp_usb.WRITE_BARRED)
        for code, reason in ptp_usb.WRITE_BARRED.items():
            with self.subTest(code=code):
                self.assertTrue(reason.strip(), f"0x{code:04x} barred without a reason")

    def test_barred_and_allowed_do_not_overlap(self):
        from xt1bridge import ptp_usb
        self.assertEqual(set(ptp_usb.WRITE_ALLOWLIST) & set(ptp_usb.WRITE_BARRED), set())

    def test_host_refusal_is_a_distinct_type(self):
        """So it cannot be caught or reported as a camera answer — the F020 confusion."""
        from xt1bridge import ptp_usb
        self.assertTrue(issubclass(ptp_usb.HostRefusal, ptp_usb.PTPTransportError))


class TestExchangeEvidence(unittest.TestCase):
    def _ex(self, **kw):
        from xt1bridge.ptp_usb import Exchange
        base = dict(operation=ptp.OP_SET_DEVICE_PROP_VALUE, params=[0xD201],
                    sent=True, response_code=ptp.RC_OK, response_params=[], data=None)
        base.update(kw)
        return Exchange(**base)

    def test_unsent_exchange_never_counts_as_a_camera_answer(self):
        """D045 in type form: 'nothing ran' must not read as 'the camera said no'."""
        ex = self._ex(sent=False, response_code=None, note="host declined")
        self.assertFalse(ex.camera_answered)
        self.assertFalse(ex.camera_refused_value)
        self.assertIn("NOT SENT", ex.describe())

    def test_sent_with_no_response_is_not_a_camera_answer(self):
        ex = self._ex(response_code=None)
        self.assertFalse(ex.camera_answered)
        self.assertIn("no response read", ex.describe())

    def test_busy_is_an_answer_but_not_a_value_refusal(self):
        ex = self._ex(response_code=ptp.RC_DEVICE_BUSY)
        self.assertTrue(ex.camera_answered)
        self.assertFalse(ex.camera_refused_value)
        self.assertFalse(ex.ok)

    def test_invalid_value_is_a_genuine_camera_value_refusal(self):
        ex = self._ex(response_code=ptp.RC_INVALID_DEVICE_PROP_VALUE)
        self.assertTrue(ex.camera_refused_value)
        self.assertIn("InvalidDevicePropValue", ex.describe())

    def test_ok_is_acceptance(self):
        self.assertTrue(self._ex().ok)
        self.assertFalse(self._ex().camera_refused_value)


if __name__ == "__main__":
    unittest.main()
