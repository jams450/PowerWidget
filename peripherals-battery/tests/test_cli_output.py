#!/usr/bin/env python3
"""CLI output contract tests (text/JSON shape documented in README)."""

import importlib.util
import io
import json
import pathlib
import unittest
from contextlib import redirect_stdout

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("batt", ROOT / "batt.py")


def load_batt():
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


class CliOutputTest(unittest.TestCase):
    def test_json_shape(self):
        batt = load_batt()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(batt.main(["--json"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(sorted(data), ["keyboard", "peripherals"])
        self.assertEqual(data["keyboard"]["label"], "Keyboard")
        self.assertEqual(
            sorted(data["keyboard"]), ["error", "label", "online", "percent"]
        )
        for supply in data["peripherals"]:
            self.assertEqual(
                sorted(supply),
                ["label", "name", "percent", "status", "voltage"],
            )

    def test_text_output_has_both_devices(self):
        batt = load_batt()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(batt.main([]), 0)
        text = out.getvalue()
        self.assertIn("Keyboard", text)
        self.assertTrue(
            "Mouse" in text or "No peripheral battery" in text,
            "expected a peripheral line or the documented empty-state line",
        )

    def test_rejects_unknown_option(self):
        batt = load_batt()
        with self.assertRaises(SystemExit):
            batt.main(["--bogus"])


if __name__ == "__main__":
    unittest.main()
