"""Quine-McCluskey prime implicant generation (Section 4.2).

- prime_implicants(): Algorithm 1 using integer cubes and hash tables (expected O(n * 3^n)).
- prime_implicants_naive(): Textbook Algorithm 6.1 pairwise comparison (O(n * 9^n) worst-case)
  used solely as a benchmark baseline.
- qm_steps(): Returns the full step-by-step merge table for educational UI display.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .cube import Cube


@dataclass(frozen=True)
class QMEntry:
    """Single row in a Quine-McCluskey grouping column."""

    pattern: str
    care: int
    value: int
    ones: int
    minterms: tuple[int, ...]
    merged: bool
    is_prime: bool


@dataclass(frozen=True)
class QMColumn:
    """One column (round k) of the Quine-McCluskey merge table."""

    round_index: int
    literals: int
    groups: dict[int, tuple[QMEntry, ...]]


def _initial_minterms(on_mask: int, dc_mask: int) -> list[int]:
    mask = on_mask | dc_mask
    out: list[int] = []
    while mask:
        lsb = mask & -mask
        out.append(lsb.bit_length() - 1)
        mask ^= lsb
    return out


def prime_implicants(n: int, on_mask: int, dc_mask: int = 0) -> list[Cube]:
    """Find all prime implicants of f = (ON, DC) using hash-table QM (Algorithm 1)."""
    full_care = (1 << n) - 1
    current: dict[int, set[int]] = {}
    mt = on_mask | dc_mask
    if mt == 0:
        return []
    values: set[int] = set()
    while mt:
        lsb = mt & -mt
        values.add(lsb.bit_length() - 1)
        mt ^= lsb
    current[full_care] = values

    primes: list[Cube] = []
    while current:
        next_level: dict[int, set[int]] = {}
        used: dict[int, set[int]] = {}
        for care, vals in current.items():
            # Iterate care bits present in this group
            bits: list[int] = []
            tmp = care
            while tmp:
                b = tmp & -tmp
                bits.append(b)
                tmp ^= b
            used_vals = used.setdefault(care, set())
            for v in vals:
                for b in bits:
                    if not (v & b):
                        partner = v | b
                        if partner in vals:
                            new_care = care & ~b
                            next_level.setdefault(new_care, set()).add(v)
                            used_vals.add(v)
                            used_vals.add(partner)
        for care, vals in current.items():
            u = used.get(care, set())
            for v in vals - u:
                primes.append(Cube(care, v))
        current = next_level

    primes.sort(key=lambda c: (c.literals(), -c.care, c.value))
    return primes


def prime_implicants_naive(n: int, on_mask: int, dc_mask: int = 0) -> list[Cube]:
    """Textbook Algorithm 6.1 pairwise-comparison QM (benchmark baseline)."""
    minterms = _initial_minterms(on_mask, dc_mask)
    if not minterms:
        return []
    level: list[Cube] = [Cube.from_minterm(n, m) for m in minterms]
    primes: set[Cube] = set()

    while level:
        # Bucket by number of 1s (textbook column grouping)
        buckets: dict[int, list[Cube]] = {}
        for c in level:
            buckets.setdefault(c.ones(), []).append(c)

        used: set[Cube] = set()
        next_set: set[Cube] = set()
        keys = sorted(buckets)
        for k in keys:
            if (k + 1) not in buckets:
                continue
            for a in buckets[k]:
                for b in buckets[k + 1]:
                    merged = a.merge(b)
                    if merged is not None:
                        next_set.add(merged)
                        used.add(a)
                        used.add(b)
        for c in level:
            if c not in used:
                primes.add(c)
        level = list(next_set)

    out = list(primes)
    out.sort(key=lambda c: (c.literals(), -c.care, c.value))
    return out


def qm_steps(
    n: int,
    on_mask: int,
    dc_mask: int = 0,
    *,
    max_display_entries: int = 512,
) -> tuple[list[QMColumn], list[Cube]]:
    """Compute both the prime implicants and the step-by-step grouping table."""
    full_care = (1 << n) - 1
    mt_list = _initial_minterms(on_mask, dc_mask)
    if not mt_list:
        return [], []

    current: dict[tuple[int, int], set[int]] = {
        (full_care, m): {m} for m in mt_list
    }
    columns: list[QMColumn] = []
    primes: list[Cube] = []
    round_idx = 0
    truncated = False

    while current:
        by_care: dict[int, set[int]] = {}
        for care, v in current:
            by_care.setdefault(care, set()).add(v)

        next_level: dict[tuple[int, int], set[int]] = {}
        used: set[tuple[int, int]] = set()
        for care, vals in by_care.items():
            bits: list[int] = []
            tmp = care
            while tmp:
                b = tmp & -tmp
                bits.append(b)
                tmp ^= b
            for v in vals:
                for b in bits:
                    if not (v & b):
                        partner = v | b
                        if partner in vals:
                            nc = care & ~b
                            src_a = current[(care, v)]
                            src_b = current[(care, partner)]
                            if (nc, v) in next_level:
                                next_level[(nc, v)].update(src_a)
                                next_level[(nc, v)].update(src_b)
                            else:
                                next_level[(nc, v)] = src_a | src_b
                            used.add((care, v))
                            used.add((care, partner))

        round_primes = [Cube(c, v) for (c, v) in current if (c, v) not in used]
        primes.extend(round_primes)

        if not truncated and len(current) <= max_display_entries:
            groups: dict[int, list[QMEntry]] = {}
            for (care, v), mts in sorted(
                current.items(), key=lambda item: (item[0][1].bit_count(), -item[0][0], item[0][1])
            ):
                cube = Cube(care, v)
                was_merged = (care, v) in used
                entry = QMEntry(
                    pattern=cube.to_pattern(n),
                    care=care,
                    value=v,
                    ones=cube.ones(),
                    minterms=tuple(sorted(mts)),
                    merged=was_merged,
                    is_prime=not was_merged,
                )
                groups.setdefault(entry.ones, []).append(entry)
            columns.append(
                QMColumn(
                    round_index=round_idx,
                    literals=n - round_idx,
                    groups={k: tuple(v) for k, v in sorted(groups.items())},
                )
            )
        else:
            truncated = True

        current = next_level
        round_idx += 1

    primes.sort(key=lambda c: (c.literals(), -c.care, c.value))
    return columns, primes


def threshold_family_mask(n: int) -> tuple[int, int]:
    """Return (on_mask, 0) for T_n(x) = 1 iff k <= |x| <= 2k where n = 3k (Prop. 4.13)."""
    if n < 3 or n % 3 != 0:
        raise ValueError("Họ hàm ngưỡng T_n yêu cầu n chia hết cho 3 và n >= 3")
    k = n // 3
    on = 0
    for m in range(1 << n):
        w = m.bit_count()
        if k <= w <= 2 * k:
            on |= 1 << m
    return on, 0


def format_prime_implicants(primes: Iterable[Cube], n: int) -> list[str]:
    return [c.to_pattern(n) for c in primes]
