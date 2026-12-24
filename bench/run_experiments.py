"""Reproducible benchmark runner matching Chapter 6 (SEED = 20261216)."""

from __future__ import annotations

import math
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logicsynth import (
    BoolFunc,
    minimize_sop,
    parse_pla,
    prime_implicants,
    prime_implicants_naive,
    minimize_multi,
    build_multi_netlist,
    map_netlist,
    netlist_stats,
    verify_netlist,
)
from logicsynth.qm import threshold_family_mask

SEED = 20261216


def bench_qm(max_n: int = 10) -> None:
    print("=== Bảng 6.4: Giai đoạn gộp QM (bảng băm vs Thuật toán 6.1) ===")
    print(f"{'n':>3} {'minterm':>8} {'|PI|':>6} {'hash (ms)':>11} {'naive (ms)':>12} {'speedup':>9}")
    rng = random.Random(SEED)
    for n in range(4, max_n + 1):
        on = 0
        for m in range(1 << n):
            if rng.random() < 0.5:
                on |= 1 << m
        repeats = 5 if n <= 9 else 3
        fast_times = []
        pis = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            pis = prime_implicants(n, on)
            fast_times.append((time.perf_counter() - t0) * 1000.0)
        fast_med = statistics.median(fast_times)

        if n <= 9:
            naive_times = []
            for _ in range(3):
                t0 = time.perf_counter()
                pis_n = prime_implicants_naive(n, on)
                naive_times.append((time.perf_counter() - t0) * 1000.0)
                assert pis == pis_n
            naive_med = statistics.median(naive_times)
            sp = f"{naive_med / max(fast_med, 1e-9):.1f}x"
            nv = f"{naive_med:.3f}"
        else:
            sp = "—"
            nv = "—"
        print(f"{n:>3} {on.bit_count():>8} {len(pis):>6} {fast_med:>11.4f} {nv:>12} {sp:>9}")


def bench_lower_bound() -> None:
    print("\n=== Bảng 6.6: Họ hàm ngưỡng T_n (Mệnh đề 4.13) ===")
    print(f"{'n':>3} {'|PI| (QM)':>10} {'n!/((n/3)!)^3':>15} {'|PI|/(3^n/n)':>13} {'time (ms)':>10}")
    for n in (3, 6, 9):
        on, dc = threshold_family_mask(n)
        t0 = time.perf_counter()
        pis = prime_implicants(n, on, dc)
        ms = (time.perf_counter() - t0) * 1000.0
        k = n // 3
        formula = math.factorial(n) // (math.factorial(k) ** 3)
        ratio = len(pis) / ((3 ** n) / n)
        print(f"{n:>3} {len(pis):>10} {formula:>15} {ratio:>13.3f} {ms:>10.2f}")


def bench_mcnc_samples() -> None:
    pla_dir = Path(__file__).resolve().parent.parent / "data" / "mcnc"
    print("\n=== Kiểm chứng mạch chuẩn MCNC có sẵn ===")
    print(f"{'mạch':<10} {'n':>2} {'m':>2} {'lits(1-out)':>11} {'gates(MO)':>10} {'AON':>6} {'NAND':>6} {'NOR':>6} {'verify':>7}")
    for p in sorted(pla_dir.glob("*.pla")):
        mf = parse_pla(p.read_text(encoding="utf-8"))
        mres = minimize_multi(mf, form="SOP")
        out_map = {f.name: cubes for f, cubes in zip(mf.outputs, mres.per_output_cubes)}
        aon = build_multi_netlist(mf.var_names, out_map, form="SOP")
        costs = {}
        ok = True
        for lib in ("AON", "NAND", "NOR"):
            mn = map_netlist(aon, library=lib)
            costs[lib] = int(netlist_stats(mn)["cost"])
            ok = ok and bool(verify_netlist(mf, mn)["verified"])
        lits_1 = sum(r.literals for r in mres.per_output_results)
        print(f"{p.stem:<10} {mf.n:>2} {mf.m:>2} {lits_1:>11} {mres.shared_gate_count:>10} {costs['AON']:>6} {costs['NAND']:>6} {costs['NOR']:>6} {'OK' if ok else 'FAIL':>7}")


if __name__ == "__main__":
    bench_qm()
    bench_lower_bound()
    bench_mcnc_samples()
