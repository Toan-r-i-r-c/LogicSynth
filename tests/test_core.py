"""Core unit & property tests (compatible with both unittest and pytest)."""

from __future__ import annotations

import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logicsynth import (
    BoolFunc,
    Cube,
    ParseError,
    eval_ast_bits,
    greedy_cover,
    parse_expression,
    parse_pla,
    prime_implicants,
    prime_implicants_naive,
    solve_cover,
)
from logicsynth.cover import independent_set_lb, is_cover, lagrangian_lb, petrick_all_min, reduce_table
from logicsynth.parser import BinNode, ConstNode, NotNode, VarNode, format_ast
from logicsynth.qm import threshold_family_mask
from tests.oracles import brute_min_cover, brute_prime_implicants


class TestCubeAndBoolFunc(unittest.TestCase):
    def test_merge_lemma(self) -> None:
        a = Cube.from_pattern("101")
        b = Cube.from_pattern("100")
        m = a.merge(b)
        self.assertIsNotNone(m)
        assert m is not None
        self.assertEqual(m.to_pattern(3), "10-")
        self.assertEqual(m.cover_mask(3), a.cover_mask(3) | b.cover_mask(3))

    def test_cannot_merge_two_diffs(self) -> None:
        self.assertIsNone(Cube.from_pattern("00").merge(Cube.from_pattern("11")))
        self.assertIsNone(Cube.from_pattern("0-").merge(Cube.from_pattern("-0")))

    def test_boolfunc_validation(self) -> None:
        with self.assertRaises(ValueError):
            BoolFunc.from_minterms(3, [1, 2], [2])  # overlap
        with self.assertRaises(ValueError):
            BoolFunc.from_minterms(3, [8])  # out of range
        with self.assertRaises(ValueError):
            BoolFunc.from_truth_string("010")  # not power of 2


class TestParser(unittest.TestCase):
    def test_printed_tree_reparses_identically(self) -> None:
        rng = random.Random(20261216)
        vnames = ["w", "x", "y", "z"]
        ops = ["and", "or", "xor", "nand", "nor", "imp", "iff"]

        def gen(depth: int):
            if depth == 0:
                choice = rng.random()
                if choice < 0.1:
                    return ConstNode(False)
                if choice < 0.2:
                    return ConstNode(True)
                return VarNode(rng.choice(vnames))
            if rng.random() < 0.2:
                return NotNode(gen(depth - 1))
            return BinNode(rng.choice(ops), gen(depth - 1), gen(depth - 1))

        for _ in range(120):
            tree = gen(rng.randint(0, 4))
            printed = format_ast(tree, fully_parenthesized=True)
            reparsed = parse_expression(printed)
            self.assertEqual(tree, reparsed)
            # Also confirm bit-parallel evaluation is well-defined
            ev = eval_ast_bits(tree, vnames)
            self.assertTrue(0 <= ev < (1 << 16))

    def test_error_position(self) -> None:
        with self.assertRaises(ParseError) as ctx:
            parse_expression("(a + b")
        self.assertIn(")", str(ctx.exception))
        self.assertIsNotNone(ctx.exception.pos)

    def test_single_letter_juxtaposition(self) -> None:
        ast = parse_expression("ab'c + a↑b", single_letter=True)
        ev = eval_ast_bits(ast, ["a", "b", "c"])
        # Check all 8 points manually
        for m in range(8):
            a = (m >> 2) & 1
            b = (m >> 1) & 1
            c = m & 1
            expected = (a & (1 - b) & c) | (1 - (a & b))
            self.assertEqual((ev >> m) & 1, expected)


class TestQuineMcCluskey(unittest.TestCase):
    def test_exhaustive_3_var_incomplete(self) -> None:
        # Check ALL 3^8 = 6,561 incomplete 3-variable Boolean functions against brute oracle
        # (Use base-3 encoding: 0=OFF, 1=ON, 2=DC)
        for code in range(3 ** 8):
            x = code
            on = 0
            dc = 0
            for m in range(8):
                d = x % 3
                x //= 3
                if d == 1:
                    on |= 1 << m
                elif d == 2:
                    dc |= 1 << m
            got = set(prime_implicants(3, on, dc))
            expected = brute_prime_implicants(3, on, dc)
            self.assertEqual(got, expected, f"Mismatch at on={on:#x}, dc={dc:#x}")

    def test_qm_fast_equals_naive(self) -> None:
        rng = random.Random(42)
        for n in (3, 4, 5, 6):
            for _ in range(10):
                on = 0
                dc = 0
                for m in range(1 << n):
                    r = rng.random()
                    if r < 0.45:
                        on |= 1 << m
                    elif r < 0.55:
                        dc |= 1 << m
                self.assertEqual(prime_implicants(n, on, dc), prime_implicants_naive(n, on, dc))

    def test_qm_lower_bound_family(self) -> None:
        for n in (3, 6, 9):
            on, dc = threshold_family_mask(n)
            pis = prime_implicants(n, on, dc)
            k = n // 3
            expected = math.factorial(n) // (math.factorial(k) ** 3)
            self.assertEqual(len(pis), expected)


class TestSetCover(unittest.TestCase):
    def test_reduction_preserves_optimum(self) -> None:
        rng = random.Random(123)
        for _ in range(40):
            n_cols = rng.randint(3, 8)
            n_rows = rng.randint(4, 10)
            row_masks = [rng.randint(0, (1 << n_cols) - 1) for _ in range(n_rows)]
            # Ensure feasibility
            full = (1 << n_cols) - 1
            union = 0
            for rm in row_masks:
                union |= rm
            if union != full:
                row_masks[-1] |= full ^ union
            weights = [rng.randint(1, 7) for _ in range(n_rows)]
            opt_brute = brute_min_cover(row_masks, weights, n_cols)
            r_rows, r_cols, ess, feasible = reduce_table(row_masks, weights, list(range(n_rows)), full)
            self.assertTrue(feasible)
            # Verify optimality preserved across Petrick, B&B, and Greedy Chvátal bound
            res_p = solve_cover(row_masks, weights, n_cols, method="petrick")
            res_b = solve_cover(row_masks, weights, n_cols, method="bnb")
            g_sol, g_cost = greedy_cover(row_masks, weights, n_cols)
            self.assertTrue(is_cover(row_masks, n_cols, res_p.selected))
            self.assertTrue(is_cover(row_masks, n_cols, res_b.selected))
            self.assertTrue(is_cover(row_masks, n_cols, g_sol))
            self.assertEqual(res_p.cost, opt_brute)
            self.assertEqual(res_b.cost, opt_brute)
            d = max((rm.bit_count() for rm in row_masks), default=1)
            harmonic_d = sum(1.0 / i for i in range(1, max(1, d) + 1))
            self.assertLessEqual(g_cost, harmonic_d * opt_brute + 1e-9)

    def test_lagrangian_bound_is_valid(self) -> None:
        rng = random.Random(999)
        for _ in range(30):
            n_cols = rng.randint(4, 8)
            n_rows = rng.randint(5, 10)
            full = (1 << n_cols) - 1
            row_masks = [rng.randint(1, full) for _ in range(n_rows)]
            union = 0
            for rm in row_masks:
                union |= rm
            row_masks[-1] |= full ^ union
            weights = [rng.randint(1, 10) for _ in range(n_rows)]
            opt = brute_min_cover(row_masks, weights, n_cols)
            _, g_cost = greedy_cover(row_masks, weights, n_cols)
            lb_i = independent_set_lb(row_masks, weights, list(range(n_rows)), full)
            lb_l, _ = lagrangian_lb(row_masks, weights, list(range(n_rows)), full, g_cost)
            self.assertLessEqual(lb_i, opt)
            self.assertLessEqual(lb_l, opt)

    def test_petrick_cyclic_table(self) -> None:
        # Classic cyclic table from textbook Example 6.7: 6 rows, 6 cols
        # A=(0,1), B=(0,2), C=(1,5), D=(2,6), E=(5,7), F=(6,7)
        rows = [
            0b000011,
            0b000101,
            0b001010,
            0b010100,
            0b101000,
            0b110000,
        ]
        weights = [1, 1, 1, 1, 1, 1]
        alts = petrick_all_min(rows, weights, list(range(6)), 0b111111)
        self.assertIsNotNone(alts)
        assert alts is not None
        self.assertEqual(len(alts), 2)
        self.assertEqual(sorted(alts), [[0, 3, 4], [1, 2, 5]])


if __name__ == "__main__":
    unittest.main()
