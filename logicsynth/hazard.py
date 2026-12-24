"""Static-1 hazard detection and hazard-free SOP synthesis (Section 4.6, Problem P4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .boolfunc import BoolFunc
from .cover import solve_cover
from .cube import Cube
from .minimize import format_sop
from .qm import prime_implicants


@dataclass(frozen=True)
class StaticHazard:
    """Pair of adjacent ON-set minterms lacking a shared covering product term."""

    a: int
    b: int
    var_index: int
    var_name: str
    a_bits: str
    b_bits: str


@dataclass(frozen=True)
class HazardFreeResult:
    """Result of static-1 hazard analysis and hazard-free SOP synthesis."""

    hazards: tuple[StaticHazard, ...]
    hazard_free_cubes: tuple[Cube, ...]
    hazard_free_expression: str
    added_cubes: tuple[Cube, ...]
    literals: int
    terms: int
    optimal: bool
    has_hazard: bool


def adjacent_on_pairs(func: BoolFunc) -> list[tuple[int, int, int]]:
    """Return all adjacent pairs (a, b, bit_idx) with a < b and a, b ∈ ON."""
    n = func.n
    on = func.on_mask
    pairs: list[tuple[int, int, int]] = []
    # Check each bit position; a has bit 0, b has bit 1
    for i in range(n):
        bit = 1 << (n - 1 - i)
        tmp = on
        while tmp:
            lsb = tmp & -tmp
            a = lsb.bit_length() - 1
            tmp ^= lsb
            if not (a & bit):
                b = a | bit
                if on & (1 << b):
                    pairs.append((a, b, i))
    return pairs


def detect_static1_hazards(
    func: BoolFunc,
    cubes: Sequence[Cube],
) -> list[StaticHazard]:
    """Apply Eichelberger's Theorem (Theorem 2.10) to detect static-1 hazards."""
    hazards: list[StaticHazard] = []
    for a, b, var_idx in adjacent_on_pairs(func):
        if not any(c.covers_point(a) and c.covers_point(b) for c in cubes):
            hazards.append(
                StaticHazard(
                    a=a,
                    b=b,
                    var_index=var_idx,
                    var_name=func.var_names[var_idx],
                    a_bits=f"{a:0{func.n}b}",
                    b_bits=f"{b:0{func.n}b}",
                )
            )
    return hazards


def minimize_hazard_free(
    func: BoolFunc,
    minimal_cubes: Sequence[Cube],
    *,
    method: str = "auto",
    time_limit: float = 5.0,
) -> HazardFreeResult:
    """Solve Problem P4: minimum SOP free of static-1 hazards (Theorem 2.10).

    Every ON minterm AND every adjacent ON pair {a, b} must be covered by a single
    prime implicant. Reuses the exact same weighted set-cover solver.
    """
    hazards = detect_static1_hazards(func, minimal_cubes)
    if not hazards:
        return HazardFreeResult(
            hazards=(),
            hazard_free_cubes=tuple(minimal_cubes),
            hazard_free_expression=format_sop(minimal_cubes, func.var_names),
            added_cubes=(),
            literals=sum(c.literals() for c in minimal_cubes),
            terms=len(minimal_cubes),
            optimal=True,
            has_hazard=False,
        )

    on_list = func.on_indices()
    pairs = adjacent_on_pairs(func)
    primes = prime_implicants(func.n, func.on_mask, func.dc_mask)

    # Columns = ON minterms + adjacent ON pairs (1-cubes)
    n_cols = len(on_list) + len(pairs)
    row_masks: list[int] = []
    for p in primes:
        rmask = 0
        for j, m in enumerate(on_list):
            if p.covers_point(m):
                rmask |= 1 << j
        offset = len(on_list)
        for j, (a, b, _) in enumerate(pairs):
            if p.covers_point(a) and p.covers_point(b):
                rmask |= 1 << (offset + j)
        row_masks.append(rmask)

    big_w = len(primes) + 1
    weights = [big_w * p.literals() + 1 for p in primes]
    cov = solve_cover(row_masks, weights, n_cols, method=method, time_limit=time_limit)
    hf_cubes = tuple(primes[i] for i in cov.selected)
    min_set = set(minimal_cubes)
    added = tuple(c for c in hf_cubes if c not in min_set)
    return HazardFreeResult(
        hazards=tuple(hazards),
        hazard_free_cubes=hf_cubes,
        hazard_free_expression=format_sop(hf_cubes, func.var_names),
        added_cubes=added,
        literals=sum(c.literals() for c in hf_cubes),
        terms=len(hf_cubes),
        optimal=cov.optimal,
        has_hazard=True,
    )
