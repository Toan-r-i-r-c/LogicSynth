"""Minimization, technology mapping, hazard-free, PLA, and textbook example tests."""

from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logicsynth import (
    BoolFunc,
    MultiBoolFunc,
    build_multi_netlist,
    detect_static1_hazards,
    map_netlist,
    minimize_multi,
    minimize_pos,
    minimize_sop,
    parse_multi_expression,
    parse_pla,
    simulate_transition,
    verify_function,
    verify_netlist,
)
from logicsynth.hazard import minimize_hazard_free
from logicsynth.netlist import netlist_stats
from tests.oracles import dp_min_sop_all_implicants


class TestTextbookExamples(unittest.TestCase):
    def test_example_6_6(self) -> None:
        # w'y' + xz + xy (6 literals, 3 terms)
        f = BoolFunc.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15], var_names=("w", "x", "y", "z"))
        res = minimize_sop(f)
        self.assertEqual(res.literals, 6)
        self.assertEqual(res.terms, 3)
        self.assertTrue(res.cover.optimal)
        self.assertEqual(set(res.expression.split(" + ")), {"w'y'", "xz", "xy"})
        self.assertTrue(verify_function(f, res.cubes)["verified"])

    def test_example_6_7_cyclic_petrick(self) -> None:
        # f = sum m(0, 1, 2, 5, 6, 7) -> 2 equivalent minimum SOPs
        f = BoolFunc.from_minterms(3, [0, 1, 2, 5, 6, 7], var_names=("x", "y", "z"))
        res = minimize_sop(f)
        self.assertEqual(res.literals, 6)
        self.assertEqual(res.terms, 3)
        self.assertEqual(len(res.alternatives), 2)
        alt_sets = {frozenset(e.split(" + ")) for e in res.alternative_expressions}
        self.assertEqual(
            alt_sets,
            {frozenset({"x'y'", "yz'", "xz"}), frozenset({"x'z'", "y'z", "xy"})},
        )

    def test_full_adder_nand_mapping(self) -> None:
        # Figure 5.2: Full adder mapped to NAND-only
        multi = parse_multi_expression("s = a^b^c; co = ab+ac+bc", single_letter=True)
        res = minimize_multi(multi, form="SOP")
        out_map = {f.name: cubes for f, cubes in zip(multi.outputs, res.per_output_cubes)}
        aon = build_multi_netlist(multi.var_names, out_map, form="SOP")
        for lib in ("AON", "NAND", "NOR"):
            mapped = map_netlist(aon, library=lib)
            ver = verify_netlist(multi, mapped)
            self.assertTrue(ver["verified"], f"Failed verify for {lib}")
        nand_net = map_netlist(aon, library="NAND")
        self.assertTrue(verify_netlist(multi, nand_net)["verified"])
        stats = netlist_stats(nand_net)
        self.assertLessEqual(int(stats["depth"]), 3)


class TestMinimizationAndMapping(unittest.TestCase):
    def test_sop_matches_dp_oracle_random_3var(self) -> None:
        rng = random.Random(77)
        for _ in range(60):
            on = 0
            dc = 0
            for m in range(8):
                r = rng.random()
                if r < 0.45:
                    on |= 1 << m
                elif r < 0.6:
                    dc |= 1 << m
            f = BoolFunc(3, on, dc)
            res = minimize_sop(f)
            dp_lits, dp_terms = dp_min_sop_all_implicants(3, on, dc)
            self.assertEqual((res.literals, res.terms), (dp_lits, dp_terms))
            self.assertTrue(verify_function(f, res.cubes, form="SOP")["verified"])

    def test_pos_correct_and_minimum(self) -> None:
        f = BoolFunc.from_minterms(4, [1, 3, 5, 7, 9], [10, 11, 12, 13, 14, 15])
        pos = minimize_pos(f)
        self.assertTrue(verify_function(f, pos.cubes, form="POS")["verified"])
        # Check mapped AON/NAND/NOR with fanin limit
        multi = MultiBoolFunc(4, f.var_names, (f,))
        aon = build_multi_netlist(f.var_names, {f.name: pos.cubes}, form="POS")
        for lib in ("AON", "NAND", "NOR"):
            for max_fi in (None, 2, 3):
                mapped = map_netlist(aon, library=lib, max_fanin=max_fi)
                self.assertTrue(verify_netlist(multi, mapped)["verified"])

    def test_static_1_hazard_and_glitch_simulation(self) -> None:
        # Classic Figure 6.4 example: x'z + xy -> hazard on (x=1->0, y=1, z=1)
        multi = parse_multi_expression("x'z + xy", single_letter=True)
        f = multi.outputs[0]
        res = minimize_sop(f)
        hazards = detect_static1_hazards(f, res.cubes)
        self.assertTrue(len(hazards) >= 1)
        hf = minimize_hazard_free(f, res.cubes)
        self.assertFalse(detect_static1_hazards(f, hf.hazard_free_cubes))
        self.assertTrue(verify_function(f, hf.hazard_free_cubes)["verified"])
        sim_min = simulate_transition(f.var_names, res.cubes, {"x": 1, "y": 1, "z": 1}, "x")
        sim_hf = simulate_transition(f.var_names, hf.hazard_free_cubes, {"x": 1, "y": 1, "z": 1}, "x")
        self.assertTrue(sim_min["has_glitch"])
        self.assertFalse(sim_hf["has_glitch"])

    def test_mcnc_pla_samples(self) -> None:
        base = Path(__file__).resolve().parent.parent / "data" / "mcnc"
        # xor5: 80 single-output literals
        xor5 = parse_pla((base / "xor5.pla").read_text(encoding="utf-8"))
        r_xor5 = minimize_multi(xor5, form="SOP")
        self.assertEqual(r_xor5.per_output_results[0].literals, 80)
        # rd53: 140 single-output literals, 31 shared gates
        rd53 = parse_pla((base / "rd53.pla").read_text(encoding="utf-8"))
        r_rd53 = minimize_multi(rd53, form="SOP")
        self.assertEqual(sum(r.literals for r in r_rd53.per_output_results), 140)
        self.assertEqual(r_rd53.shared_gate_count, 31)


if __name__ == "__main__":
    unittest.main()
