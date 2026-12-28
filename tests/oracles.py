"""Independent brute-force mathematical oracles for cross-checking (Table 6.1)."""

from __future__ import annotations

import itertools
from typing import Sequence

from logicsynth.cube import Cube


def brute_prime_implicants(n: int, on_mask: int, dc_mask: int = 0) -> set[Cube]:
    """Enumerate all 3^n cubes over {0, 1, -} and filter maximal implicants."""
    care_all = on_mask | dc_mask
    implicants: set[Cube] = set()
    for pat in itertools.product("01-", repeat=n):
        c = Cube.from_pattern("".join(pat))
        cm = c.cover_mask(n)
        if cm and (cm & ~care_all) == 0:
            implicants.add(c)
    primes: set[Cube] = set()
    for c in implicants:
        is_prime = True
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if c.care & bit:
                larger = Cube(c.care & ~bit, c.value & ~bit)
                if larger in implicants:
                    is_prime = False
                    break
        if is_prime:
            primes.add(c)
    return primes


def brute_min_cover(row_masks: Sequence[int], weights: Sequence[int], n_cols: int) -> int:
    """Enumerate all 2^R subsets of rows to find exact minimum cover cost."""
    if n_cols == 0:
        return 0
    target = (1 << n_cols) - 1
    r = len(row_masks)
    best = 10**18
    for subset in range(1, 1 << r):
        cov = 0
        cost = 0
        tmp = subset
        while tmp:
            lsb = tmp & -tmp
            idx = lsb.bit_length() - 1
            cov |= row_masks[idx]
            cost += weights[idx]
            tmp ^= lsb
        if (cov & target) == target and cost < best:
            best = cost
    return best


def dp_min_sop_all_implicants(n: int, on_mask: int, dc_mask: int = 0) -> tuple[int, int]:
    """DP over ALL implicants (not assuming Theorem 6.5) returning (min_literals, min_terms)."""
    if on_mask == 0:
        return (0, 0)
    care_all = on_mask | dc_mask
    implicants: list[tuple[int, int]] = []  # (on_hit_mask, literals)
    for pat in itertools.product("01-", repeat=n):
        c = Cube.from_pattern("".join(pat))
        cm = c.cover_mask(n)
        if cm and (cm & ~care_all) == 0:
            hit = cm & on_mask
            if hit:
                implicants.append((hit, c.literals()))
    # Deduplicate keeping smallest literal count per hit mask
    best_by_hit: dict[int, int] = {}
    for hit, lits in implicants:
        if hit not in best_by_hit or lits < best_by_hit[hit]:
            best_by_hit[hit] = lits
    items = list(best_by_hit.items())

    dp: dict[int, tuple[int, int]] = {0: (0, 0)}
    for hit, lits in items:
        snapshot = list(dp.items())
        for covered, (cl, ct) in snapshot:
            nc = covered | hit
            if nc == covered:
                continue
            cand = (cl + lits, ct + 1)
            if nc not in dp or cand < dp[nc]:
                dp[nc] = cand
    return dp[on_mask]
