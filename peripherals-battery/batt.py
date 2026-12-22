#!/usr/bin/env python3
"""Report battery levels of wireless peripherals attached through 2.4 GHz dongles.

Supported devices:
  * ROYUAN 2.4G Wireless Keyboard (USB 3151:4011): the receiver answers vendor
    HID feature report opcode 0xF7 on its configuration interface (usage page
    0xFFFF, 64-byte feature report, report ID 0).
  * Any peripheral battery the kernel exposes with POWER_SUPPLY_SCOPE=Device,
    e.g. the VXE NordicMouse battery provided by the kysona driver.

Usage:
  batt.py            human readable summary
  batt.py --json     machine readable output for the Plasma widget
"""

from __future__ import annotations

import argparse
import errno
import fcntl
import glob
import json
import os
import sys
import time

REPORT_LEN = 65  # report ID byte + 64 data bytes
HIDIOCSFEATURE = 0x06
HIDIOCGFEATURE = 0x07
OPCODE_RECEIVER_STATUS = 0xF7
ROYUAN_HID_ID = "0003:00003151:00004011"
ROYUAN_CONFIG_PHYS = "input2"
HIDRAW_GLOB = "/sys/class/hidraw/hidraw*"
POWER_SUPPLY_GLOB = "/sys/class/power_supply/*"
ANSWER_DELAY = 0.06
INSTALL_HINT = "install udev/99-peripherals-battery.rules"


def build_status_request() -> bytearray:
    """Build the 65-byte HIDIOCSFEATURE buffer asking the receiver for status."""
    request = bytearray(REPORT_LEN)
    request[1] = OPCODE_RECEIVER_STATUS
    request[8] = (0xFF - sum(request[1:8])) & 0xFF
    return request


def parse_royuan_status(reply: bytes) -> dict:
    """Decode a 0xF7 receiver status reply; byte 0 holds report ID 0."""
    if len(reply) < REPORT_LEN:
        raise ValueError("short reply: %d bytes" % len(reply))
    data = reply[1:]
    raw_percent = data[1]
    return {
        "battery_raw": raw_percent,
        "percent": raw_percent if 0 < raw_percent <= 100 else None,
        "online": data[3] == 0,
        "links": data[6],
    }


def parse_supply_uevent(text: str):
    """Parse a power_supply uevent; return a peripheral battery dict or None."""
    props = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            props[key] = value
    if props.get("POWER_SUPPLY_TYPE") != "Battery":
        return None
    if props.get("POWER_SUPPLY_SCOPE") != "Device":
        return None

    name = props.get("POWER_SUPPLY_MODEL_NAME") or props.get("POWER_SUPPLY_NAME", "")
    capacity = props.get("POWER_SUPPLY_CAPACITY")
    voltage_now = props.get("POWER_SUPPLY_VOLTAGE_NOW")
    return {
        "label": device_label(name),
        "name": name,
        "percent": int(capacity) if capacity is not None else None,
        "voltage": round(int(voltage_now) / 1_000_000, 3) if voltage_now else None,
        "status": props.get("POWER_SUPPLY_STATUS", ""),
    }


def device_label(name: str) -> str:
    lowered = name.lower()
    if "keyboard" in lowered:
        return "Keyboard"
    if "mouse" in lowered:
        return "Mouse"
    return name or "Peripheral"


def read_peripheral_batteries(glob_pattern: str = POWER_SUPPLY_GLOB) -> list:
    """Read every kernel-exposed peripheral battery (scope Device)."""
    supplies = []
    for path in sorted(glob.glob(glob_pattern)):
        uevent = os.path.join(path, "uevent")
        try:
            with open(uevent, encoding="utf-8") as handle:
                parsed = parse_supply_uevent(handle.read())
        except OSError:
            continue
        if parsed is not None:
            supplies.append(parsed)
    return supplies


def find_keyboard_node(sysfs_glob: str = HIDRAW_GLOB):
    """Locate the hidraw node of the ROYUAN receiver configuration interface."""
    for path in sorted(glob.glob(sysfs_glob)):
        uevent = os.path.join(path, "device", "uevent")
        try:
            with open(uevent, encoding="utf-8") as handle:
                content = handle.read()
        except OSError:
            continue
        if ("HID_ID=" + ROYUAN_HID_ID) in content and ROYUAN_CONFIG_PHYS in content:
            return os.path.join("/dev", os.path.basename(path))
    return None


def _hidraw_request(number: int) -> int:
    return (3 << 30) | (REPORT_LEN << 16) | (ord("H") << 8) | number


def read_royuan_status(node: str) -> dict:
    """Query the ROYUAN receiver over its vendor feature report."""
    fd = os.open(node, os.O_RDWR)
    try:
        request = build_status_request()
        fcntl.ioctl(fd, _hidraw_request(HIDIOCSFEATURE), request, True)
        time.sleep(ANSWER_DELAY)
        reply = bytearray(REPORT_LEN)
        fcntl.ioctl(fd, _hidraw_request(HIDIOCGFEATURE), reply, True)
    finally:
        os.close(fd)
    return parse_royuan_status(bytes(reply))


def collect() -> dict:
    """Collect the keyboard status and every peripheral battery."""
    keyboard = {
        "label": "Keyboard",
        "percent": None,
        "online": None,
        "error": None,
    }
    try:
        node = find_keyboard_node()
        if node is None:
            keyboard["error"] = "ROYUAN 2.4G receiver not found"
        else:
            status = read_royuan_status(node)
            keyboard["percent"] = status["percent"]
            keyboard["online"] = status["online"]
    except PermissionError:
        keyboard["error"] = "permission denied reading %s; %s" % (node, INSTALL_HINT)
    except OSError as exc:
        if exc.errno == errno.EACCES:
            keyboard["error"] = "permission denied reading %s; %s" % (node, INSTALL_HINT)
        else:
            keyboard["error"] = "receiver query failed: %s" % exc.strerror
    return {"keyboard": keyboard, "peripherals": read_peripheral_batteries()}


def render_text(data: dict) -> str:
    lines = []
    keyboard = data["keyboard"]
    if keyboard["error"]:
        lines.append("Keyboard  unavailable (%s)" % keyboard["error"])
    else:
        percent = (
            "%d %%" % keyboard["percent"]
            if keyboard["percent"] is not None
            else "unknown"
        )
        state = "online" if keyboard["online"] else "sleeping/off"
        lines.append("Keyboard  %s  %s" % (percent, state))

    for supply in data["peripherals"]:
        parts = [
            supply["label"],
            "%d %%" % supply["percent"] if supply["percent"] is not None else "unknown",
        ]
        if supply["voltage"] is not None:
            parts.append("%.3f V" % supply["voltage"])
        if supply["status"]:
            parts.append(supply["status"])
        if supply["name"]:
            parts.append("(%s)" % supply["name"])
        lines.append("  ".join(parts))

    if not data["peripherals"]:
        lines.append("No peripheral battery exposed by the kernel")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Show battery levels of wireless peripherals on 2.4 GHz dongles."
    )
    parser.add_argument(
        "--json", action="store_true", help="print machine readable JSON"
    )
    args = parser.parse_args(argv)

    data = collect()
    if args.json:
        json.dump(data, sys.stdout)
        sys.stdout.write("\n")
    else:
        print(render_text(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
