#!/usr/bin/env python3
"""Tests for batt.py (wireless peripheral battery reader)."""

import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("batt", ROOT / "batt.py")


def load_batt():
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


class FakeSysfsTest(unittest.TestCase):
    def setUp(self):
        self.batt = load_batt()

    def test_status_request_layout(self):
        req = self.batt.build_status_request()
        self.assertEqual(len(req), self.batt.REPORT_LEN)
        self.assertEqual(req[0], 0x00, "report ID")
        self.assertEqual(req[1], 0xF7, "receiver status opcode")
        self.assertEqual(bytes(req[2:8]), b"\x00" * 6)
        self.assertEqual(req[8], 0xFF - 0xF7, "checksum")
        self.assertEqual(bytes(req[9:]), b"\x00" * (self.batt.REPORT_LEN - 9))

    def test_parse_royuan_status_online(self):
        raw = bytes.fromhex("00004a0000010101") + bytes(self.batt.REPORT_LEN - 8)
        status = self.batt.parse_royuan_status(raw)
        self.assertEqual(status["percent"], 74)
        self.assertTrue(status["online"])
        self.assertEqual(status["links"], 1)

    def test_parse_royuan_status_sleeping_without_percent(self):
        raw = bytes.fromhex("0000000101000100") + bytes(self.batt.REPORT_LEN - 8)
        status = self.batt.parse_royuan_status(raw)
        self.assertIsNone(status["percent"], "0 is not a valid percentage")
        self.assertFalse(status["online"])

    def test_parse_royuan_status_rejects_short_reply(self):
        with self.assertRaises(ValueError):
            self.batt.parse_royuan_status(b"\x00\x4a")

    def test_parse_supply_uevent_peripheral(self):
        uevent = "\n".join(
            [
                "DEVTYPE=power_supply",
                "POWER_SUPPLY_NAME=kysona-test-battery",
                "POWER_SUPPLY_TYPE=Battery",
                "POWER_SUPPLY_STATUS=Discharging",
                "POWER_SUPPLY_PRESENT=1",
                "POWER_SUPPLY_ONLINE=1",
                "POWER_SUPPLY_VOLTAGE_NOW=3925000",
                "POWER_SUPPLY_CAPACITY=55",
                "POWER_SUPPLY_SCOPE=Device",
                "POWER_SUPPLY_MODEL_NAME=Compx VXE NordicMouse 1K Dongle",
            ]
        )
        supply = self.batt.parse_supply_uevent(uevent)
        self.assertEqual(supply["percent"], 55)
        self.assertEqual(supply["voltage"], 3.925)
        self.assertEqual(supply["status"], "Discharging")
        self.assertEqual(supply["name"], "Compx VXE NordicMouse 1K Dongle")

    def test_parse_supply_uevent_ignores_system_battery(self):
        uevent = "\n".join(
            [
                "POWER_SUPPLY_NAME=BAT1",
                "POWER_SUPPLY_TYPE=Battery",
                "POWER_SUPPLY_CAPACITY=80",
                "POWER_SUPPLY_SCOPE=System",
            ]
        )
        self.assertIsNone(self.batt.parse_supply_uevent(uevent))

    def test_read_peripheral_batteries_filters_and_sorts(self):
        with tempfile.TemporaryDirectory() as tmp:
            system = pathlib.Path(tmp) / "BAT0"
            system.mkdir()
            (system / "uevent").write_text(
                "POWER_SUPPLY_NAME=BAT0\nPOWER_SUPPLY_TYPE=Battery\n"
                "POWER_SUPPLY_CAPACITY=90\nPOWER_SUPPLY_SCOPE=System\n"
            )
            mouse = pathlib.Path(tmp) / "kysona-test-battery"
            mouse.mkdir()
            (mouse / "uevent").write_text(
                "POWER_SUPPLY_NAME=kysona-test-battery\nPOWER_SUPPLY_TYPE=Battery\n"
                "POWER_SUPPLY_CAPACITY=55\nPOWER_SUPPLY_SCOPE=Device\n"
                "POWER_SUPPLY_MODEL_NAME=Compx VXE NordicMouse 1K Dongle\n"
            )
            supplies = self.batt.read_peripheral_batteries(str(pathlib.Path(tmp) / "*"))
        self.assertEqual(len(supplies), 1)
        self.assertEqual(supplies[0]["percent"], 55)
        self.assertEqual(supplies[0]["name"], "Compx VXE NordicMouse 1K Dongle")

    def test_find_keyboard_node_picks_config_interface(self):
        with tempfile.TemporaryDirectory() as tmp:
            entries = {
                "hidraw7": ("0003:00003151:00004011", "usb-0000:00:14.0-5.2/input0"),
                "hidraw8": ("0003:00003151:00004011", "usb-0000:00:14.0-5.2/input1"),
                "hidraw9": ("0003:00003151:00004011", "usb-0000:00:14.0-5.2/input2"),
                "hidraw4": ("0003:00003554:0000F58A", "usb-0000:00:14.0-5.1/input0"),
            }
            for name, (hid_id, phys) in entries.items():
                dev = pathlib.Path(tmp) / name / "device"
                dev.mkdir(parents=True)
                (dev / "uevent").write_text(
                    "HID_ID=%s\nHID_PHYS=%s\n" % (hid_id, phys)
                )
            node = self.batt.find_keyboard_node(str(pathlib.Path(tmp) / "hidraw*"))
        self.assertEqual(node, "/dev/hidraw9")


if __name__ == "__main__":
    unittest.main()
