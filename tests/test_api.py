"""API handler and fuzz tests ensuring zero 500 crashes (R6)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logicsynth_api.handlers import call


class TestAPIHandlers(unittest.TestCase):
    def test_health(self) -> None:
        data = json.loads(call("health"))
        self.assertEqual(data["status"], "ok")

    def test_synthesize_example_6_6(self) -> None:
        res = json.loads(
            call(
                "synthesize",
                json.dumps(
                    {
                        "mode": "minterms",
                        "n": 4,
                        "terms": "0,1,4-7,13-15",
                        "form": "SOP",
                        "library": "NAND",
                    }
                ),
            )
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["outputs"][0]["literals"], 6)
        self.assertTrue(res["verified"]["verified"])
        self.assertIn("<svg", res["outputs"][0]["kmap_svg"])
        self.assertIn("<svg", res["circuit"]["schematic_svg"])
        self.assertIn("module logicsynth_circuit", res["circuit"]["verilog"])

    def test_simulate_hazard_waveform(self) -> None:
        res = json.loads(
            call(
                "simulate",
                json.dumps(
                    {
                        "mode": "expr",
                        "expr": "x'z + xy",
                        "single_letter": True,
                        "toggle_var": "x",
                        "values": {"x": 1, "y": 1, "z": 1},
                    }
                ),
            )
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["minimal"]["has_glitch"])
        self.assertFalse(res["hazard_free"]["has_glitch"])

    def test_fuzz_never_crashes(self) -> None:
        bad_payloads = [
            "{not-json",
            json.dumps({"mode": "minterms", "n": 0}),
            json.dumps({"mode": "invalid"}),
            json.dumps({"mode": "minterms", "n": 99, "terms": "0"}),
            json.dumps({"mode": "minterms", "n": 3, "terms": "99"}),
            json.dumps({"mode": "minterms", "n": 3, "terms": "0,1", "dont_cares": "1"}),
            json.dumps({"mode": "truth", "truth": "010"}),
            json.dumps({"mode": "truth", "truth": "01ab"}),
            json.dumps({"mode": "expr", "expr": ""}),
            json.dumps({"mode": "expr", "expr": "(a+b"}),
            json.dumps({"mode": "expr", "expr": "a $$ b"}),
            json.dumps({"mode": "pla", "pla": ".i 3\n11 1\n.e"}),
            json.dumps({"mode": "minterms", "n": 3, "terms": "1,2", "library": "BOGUS"}),
            json.dumps({"mode": "minterms", "n": 3, "terms": "1,2", "max_fanin": 1}),
            json.dumps({"mode": "minterms", "n": 3, "terms": "1,2", "cost": {"NAND": [-1, 2]}}),
        ]
        for p in bad_payloads:
            out = json.loads(call("synthesize", p))
            self.assertFalse(out["ok"])
            self.assertEqual(out["status"], 400)
            self.assertTrue(out.get("error"))


if __name__ == "__main__":
    unittest.main()
