"""Weighted set-cover solver for prime implicant tables (Section 4.3).

Every row r is stored as an integer bitmask of the columns it covers.
Supports:
- Reduction rules to fixpoint (essential rows, column dominance, row dominance)
- Petrick's method (enumerates all minimum-cost equivalent covers)
- Branch & Bound with independent-set LB, greedy dual LP LB, and root
  Lagrangian subgradient LB with reduced-cost fixing
- Chvátal greedy heuristic (guaranteed H(d) approximation ratio)
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Sequence


@dataclass(frozen=True)
class CoverResult:
    """Result returned by every set-cover solver."""

    selected: tuple[int, ...]
    cost: int
    lower_bound: int
    upper_bound: int
    optimal: bool
    method: str
    nodes: int = 0
    essentials: tuple[int, ...] = ()
    alternatives: tuple[tuple[int, ...], ...] = ()
    reduction_log: tuple[str, ...] = ()
    elapsed_ms: float = 0.0
    lb_root_indep: int = 0
    lb_root_lagrangian: int = 0

    @property
    def gap_ratio(self) -> float:
        if self.lower_bound <= 0:
            return 0.0
        return max(0.0, (self.upper_bound - self.lower_bound) / self.lower_bound)


def is_cover(row_masks: Sequence[int], n_cols: int, chosen: Sequence[int]) -> bool:
    """Return True iff the selected rows cover all columns 0..n_cols-1."""
    if n_cols == 0:
        return True
    target = (1 << n_cols) - 1
    covered = 0
    for r in chosen:
        covered |= row_masks[r]
    return (covered & target) == target


def _prune_redundant(
    row_masks: Sequence[int],
    weights: Sequence[int],
    chosen: list[int],
    col_mask: int,
) -> list[int]:
    """Drop redundant rows in descending order of weight."""
    # Precompute column coverage count
    selected = sorted(set(chosen), key=lambda r: (-weights[r], r))
    active = list(selected)
    for r in selected:
        others_union = 0
        for s in active:
            if s != r:
                others_union |= row_masks[s]
        if (others_union & col_mask) == col_mask:
            active.remove(r)
    return sorted(active)


def greedy_cover(
    row_masks: Sequence[int],
    weights: Sequence[int],
    n_cols: int,
    *,
    col_mask: int | None = None,
    active_rows: Sequence[int] | None = None,
) -> tuple[list[int], int]:
    """Chvátal greedy weighted set cover (Theorem 4.7, ratio <= H(d))."""
    target = ((1 << n_cols) - 1) if col_mask is None else col_mask
    if target == 0:
        return [], 0
    rows = list(range(len(row_masks))) if active_rows is None else list(active_rows)
    uncovered = target
    chosen: list[int] = []
    remaining = set(rows)
    while uncovered:
        best_r = -1
        best_score = math.inf
        best_cov = 0
        for r in remaining:
            cov = (row_masks[r] & uncovered).bit_count()
            if cov == 0:
                continue
            score = weights[r] / cov
            if score < best_score - 1e-12 or (
                abs(score - best_score) <= 1e-12 and (cov > best_cov or (cov == best_cov and r < best_r))
            ):
                best_score = score
                best_cov = cov
                best_r = r
        if best_r < 0:
            raise ValueError("Bảng phủ vô nghiệm: tồn tại cột không có hàng nào phủ")
        chosen.append(best_r)
        remaining.remove(best_r)
        uncovered &= ~row_masks[best_r]
    chosen = _prune_redundant(row_masks, weights, chosen, target)
    cost = sum(weights[r] for r in chosen)
    return chosen, cost


def reduce_table(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: list[int],
    col_mask: int,
    *,
    record_log: bool = False,
    log: list[str] | None = None,
) -> tuple[list[int], int, list[int], bool]:
    """Apply Lemma 4.3 reductions (essential rows, column/row dominance) to fixpoint.

    Returns (remaining_rows, remaining_col_mask, picked_essential_rows, feasible).
    """
    rows = [r for r in active_rows if (row_masks[r] & col_mask) != 0]
    uncov = col_mask
    picked: list[int] = []

    while uncov:
        changed = False

        # Filter zero-coverage rows
        rows = [r for r in rows if (row_masks[r] & uncov) != 0]

        # Build column -> list of covering rows
        col_bits: list[int] = []
        tmp = uncov
        while tmp:
            b = tmp & -tmp
            col_bits.append(b)
            tmp ^= b

        # (a) Essential rows: column covered by exactly one row
        essential_found: list[int] = []
        essential_set: set[int] = set()
        col_row_masks: list[tuple[int, int]] = []  # (col_bit, mask_of_row_indices_in_rows)
        for cb in col_bits:
            rmask = 0
            last_r = -1
            count = 0
            for idx, r in enumerate(rows):
                if row_masks[r] & cb:
                    rmask |= 1 << idx
                    last_r = r
                    count += 1
            if count == 0:
                return [], uncov, picked, False
            if count == 1 and last_r not in essential_set:
                essential_set.add(last_r)
                essential_found.append(last_r)
            col_row_masks.append((cb, rmask))

        if essential_found:
            for r in sorted(essential_found):
                picked.append(r)
                uncov &= ~row_masks[r]
                if record_log and log is not None:
                    log.append(f"Thiết yếu: chọn hàng {r} (chi phí {weights[r]})")
            rows = [r for r in rows if r not in essential_set and (row_masks[r] & uncov) != 0]
            changed = True
            continue

        # (b) Column dominance: drop column b if exists a != b with rows(a) ⊆ rows(b)
        drop_cols = 0
        m = len(col_row_masks)
        for i in range(m):
            cb_a, ra = col_row_masks[i]
            if drop_cols & cb_a:
                continue
            for j in range(m):
                if i == j:
                    continue
                cb_b, rb = col_row_masks[j]
                if drop_cols & cb_b:
                    continue
                if (ra & rb) == ra:
                    if ra == rb and i > j:
                        continue
                    drop_cols |= cb_b
                    if record_log and log is not None:
                        c_idx_a = cb_a.bit_length() - 1
                        c_idx_b = cb_b.bit_length() - 1
                        log.append(f"Cột trội: xóa cột m{c_idx_b} (bị trội bởi m{c_idx_a})")
        if drop_cols:
            uncov &= ~drop_cols
            changed = True
            continue

        # (c) Row dominance: drop row r if exists s != r with S_r ⊆ S_s and w_s <= w_r
        drop_rows: set[int] = set()
        r_masked = [(r, row_masks[r] & uncov, weights[r]) for r in rows]
        n_r = len(r_masked)
        for i in range(n_r):
            r, sr, wr = r_masked[i]
            if r in drop_rows:
                continue
            for j in range(n_r):
                if i == j:
                    continue
                s, ss, ws = r_masked[j]
                if s in drop_rows:
                    continue
                if (sr & ss) == sr and ws <= wr:
                    if sr == ss and ws == wr and i < j:
                        continue
                    drop_rows.add(r)
                    if record_log and log is not None:
                        log.append(f"Hàng bị trội: xóa hàng {r} (nhường cho hàng {s})")
                    break
        if drop_rows:
            rows = [r for r in rows if r not in drop_rows]
            changed = True

        if not changed:
            break

    return rows, uncov, picked, True


def _absorb_products(products: list[int]) -> list[int]:
    """Apply absorption law X + XY = X on a list of row-index bitmasks."""
    # Sort by popcount ascending so smaller sets come first
    uniq = sorted(set(products), key=lambda x: (x.bit_count(), x))
    kept: list[int] = []
    for p in uniq:
        subsumed = False
        for k in kept:
            if (k & p) == k:
                subsumed = True
                break
        if not subsumed:
            kept.append(p)
    return kept


def petrick_all_min(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: Sequence[int],
    col_mask: int,
    *,
    max_products: int = 20_000,
    max_alternatives: int = 32,
) -> list[list[int]] | None:
    """Run Petrick's method on a reduced core table (Lemma 4.4).

    Returns list of all minimum-cost solutions (up to max_alternatives),
    or None if product expansion exceeds max_products.
    """
    if col_mask == 0:
        return [[]]
    local_rows = list(active_rows)
    row_to_bit = {r: 1 << i for i, r in enumerate(local_rows)}

    # Build clauses (one per uncovered column), smallest first
    clauses: list[int] = []
    tmp = col_mask
    while tmp:
        cb = tmp & -tmp
        tmp ^= cb
        clause = 0
        for r in local_rows:
            if row_masks[r] & cb:
                clause |= row_to_bit[r]
        if clause == 0:
            return None
        clauses.append(clause)

    clauses.sort(key=lambda c: c.bit_count())

    # Expand product-of-sums with absorption after each step
    products: list[int] = []
    first = clauses[0]
    while first:
        b = first & -first
        products.append(b)
        first ^= b

    for clause in clauses[1:]:
        bits: list[int] = []
        c = clause
        while c:
            b = c & -c
            bits.append(b)
            c ^= b

        next_set: set[int] = set()
        for p in products:
            if p & clause:
                next_set.add(p)
            else:
                for b in bits:
                    next_set.add(p | b)
            if len(next_set) > max_products * 2:
                return None
        products = _absorb_products(list(next_set))
        if len(products) > max_products:
            return None

    # Score surviving minimal covers
    best_cost = math.inf
    best_sols: list[list[int]] = []
    local_weights = [weights[r] for r in local_rows]
    for p in products:
        cost = 0
        tmp_p = p
        while tmp_p:
            b = tmp_p & -tmp_p
            cost += local_weights[b.bit_length() - 1]
            tmp_p ^= b
        if cost < best_cost:
            best_cost = cost
            sol = []
            tmp_p = p
            while tmp_p:
                b = tmp_p & -tmp_p
                sol.append(local_rows[b.bit_length() - 1])
                tmp_p ^= b
            best_sols = [sorted(sol)]
        elif cost == best_cost and len(best_sols) < max_alternatives:
            sol = []
            tmp_p = p
            while tmp_p:
                b = tmp_p & -tmp_p
                sol.append(local_rows[b.bit_length() - 1])
                tmp_p ^= b
            best_sols.append(sorted(sol))
    return best_sols


def independent_set_lb(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: Sequence[int],
    col_mask: int,
) -> int:
    """Lemma 4.5: lower bound via greedy pairwise-disjoint columns."""
    if col_mask == 0:
        return 0
    cols: list[tuple[int, int, int]] = []  # (deg, min_w, cb)
    tmp = col_mask
    while tmp:
        cb = tmp & -tmp
        tmp ^= cb
        deg = 0
        min_w = 10**18
        for r in active_rows:
            if row_masks[r] & cb:
                deg += 1
                w = weights[r]
                if w < min_w:
                    min_w = w
        if deg == 0:
            return 10**18
        cols.append((deg, min_w, cb))

    # Prefer low-degree, high-minimum-weight columns
    cols.sort(key=lambda t: (t[0], -t[1]))
    blocked_rows: set[int] = set()
    lb = 0
    for _, min_w, cb in cols:
        conflict = False
        covering: list[int] = []
        for r in active_rows:
            if row_masks[r] & cb:
                if r in blocked_rows:
                    conflict = True
                    break
                covering.append(r)
        if not conflict:
            lb += min_w
            blocked_rows.update(covering)
    return lb


def greedy_dual_lb(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: Sequence[int],
    col_mask: int,
) -> int:
    """Weak LP duality lower bound: feasible dual assignment u_c >= 0."""
    if col_mask == 0:
        return 0
    rem = {r: float(weights[r]) for r in active_rows}
    col_rows: dict[int, list[int]] = {}
    tmp = col_mask
    while tmp:
        cb = tmp & -tmp
        tmp ^= cb
        cr = [r for r in active_rows if row_masks[r] & cb]
        if not cr:
            return 10**18
        col_rows[cb] = cr

    order = sorted(col_rows.keys(), key=lambda c: len(col_rows[c]))
    dual_sum = 0.0
    for cb in order:
        cr = col_rows[cb]
        inc = min(rem[r] for r in cr)
        if inc > 0.0:
            dual_sum += inc
            for r in cr:
                rem[r] -= inc
    return int(math.ceil(dual_sum - 1e-9))


def lagrangian_lb(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: Sequence[int],
    col_mask: int,
    ub: int,
    *,
    max_iters: int = 300,
) -> tuple[int, list[int]]:
    """Lagrangian relaxation lower bound via subgradient optimization (Section 4.3.3).

    Returns (integer_lb, reduced_cost_fixed_out_rows).
    """
    if col_mask == 0:
        return 0, []
    cols: list[int] = []
    tmp = col_mask
    while tmp:
        cb = tmp & -tmp
        tmp ^= cb
        cols.append(cb)
    n_c = len(cols)
    col_idx = {cb: i for i, cb in enumerate(cols)}

    row_cols: list[list[int]] = []
    row_w: list[float] = []
    for r in active_rows:
        m = row_masks[r] & col_mask
        cs: list[int] = []
        t = m
        while t:
            cb = t & -t
            t ^= cb
            cs.append(col_idx[cb])
        row_cols.append(cs)
        row_w.append(float(weights[r]))

    # Initialize multipliers from min(w_r / |S_r|) covering each column
    u = [0.0] * n_c
    for cs, w in zip(row_cols, row_w):
        if cs:
            share = w / len(cs)
            for ci in cs:
                if u[ci] == 0.0 or share < u[ci]:
                    u[ci] = share

    best_l = -math.inf
    best_u = u[:]
    lam = 1.5
    no_improve = 0

    for _ in range(max_iters):
        subgrad = [1.0] * n_c
        l_val = sum(u)
        for cs, w in zip(row_cols, row_w):
            rc = w - sum(u[ci] for ci in cs)
            if rc < 0.0:
                l_val += rc
                for ci in cs:
                    subgrad[ci] -= 1.0
        if l_val > best_l + 1e-9:
            best_l = l_val
            best_u = u[:]
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= 25:
                lam *= 0.65
                no_improve = 0
                if lam < 0.01:
                    break

        norm_sq = sum(g * g for g in subgrad)
        if norm_sq < 1e-12:
            break
        if math.ceil(best_l - 1e-9) >= ub:
            break
        step = lam * max(1.0, float(ub) - l_val) / norm_sq
        for ci in range(n_c):
            nv = u[ci] + step * subgrad[ci]
            u[ci] = nv if nv > 0.0 else 0.0

    int_lb = max(0, int(math.ceil(best_l - 1e-9)))
    fixed_out: list[int] = []
    if int_lb < ub:
        for r, cs, w in zip(active_rows, row_cols, row_w):
            rc = w - sum(best_u[ci] for ci in cs)
            if rc > 0.0 and best_l + rc >= float(ub) - 1e-9:
                fixed_out.append(r)
    return int_lb, fixed_out


def branch_and_bound(
    row_masks: Sequence[int],
    weights: Sequence[int],
    active_rows: Sequence[int],
    col_mask: int,
    *,
    time_limit: float = 10.0,
    node_limit: int = 200_000,
    base_picked: Sequence[int] = (),
    use_lagrangian: bool = True,
) -> tuple[list[int], int, int, int, bool, int, int, int]:
    """Algorithm 2: Branch & Bound with certified lower bound (Theorem 4.6).

    Returns (best_rows, best_cost, lower_bound, upper_bound, optimal, nodes, lb_indep, lb_lag).
    """
    start = time.perf_counter()
    base_cost = sum(weights[r] for r in base_picked)

    # Initial upper bound from Chvátal greedy
    g_sol, g_cost = greedy_cover(row_masks, weights, 0, col_mask=col_mask, active_rows=active_rows)
    best_sol = list(base_picked) + g_sol
    best_cost = base_cost + g_cost

    # Root lower bounds
    lb_indep = independent_set_lb(row_masks, weights, active_rows, col_mask)
    lb_dual = greedy_dual_lb(row_masks, weights, active_rows, col_mask)
    root_rows = list(active_rows)
    lb_lag = 0
    if use_lagrangian and col_mask != 0 and len(active_rows) > 0:
        lb_lag, fixed_out = lagrangian_lb(row_masks, weights, root_rows, col_mask, g_cost)
        if fixed_out:
            fixed_set = set(fixed_out)
            root_rows = [r for r in root_rows if r not in fixed_set]
    root_lb = base_cost + max(lb_indep, lb_dual, lb_lag)

    if root_lb >= best_cost:
        return sorted(best_sol), best_cost, best_cost, best_cost, True, 1, base_cost + lb_indep, base_cost + lb_lag

    nodes = 0
    aborted = False
    open_min_lb = 10**18

    def search(rows: list[int], uncov: int, picked: list[int], picked_cost: int) -> None:
        nonlocal best_sol, best_cost, nodes, aborted, open_min_lb

        nodes += 1
        if nodes > node_limit or (nodes & 63 == 0 and time.perf_counter() - start > time_limit):
            aborted = True
            open_min_lb = min(open_min_lb, picked_cost + independent_set_lb(row_masks, weights, rows, uncov))
            return

        r_rows, r_uncov, r_ess, feasible = reduce_table(row_masks, weights, rows, uncov)
        if not feasible:
            return
        if r_ess:
            picked = picked + r_ess
            picked_cost += sum(weights[r] for r in r_ess)

        if r_uncov == 0:
            if picked_cost < best_cost:
                best_cost = picked_cost
                best_sol = picked
            return

        lb_here = max(
            independent_set_lb(row_masks, weights, r_rows, r_uncov),
            greedy_dual_lb(row_masks, weights, r_rows, r_uncov),
        )
        node_lb = picked_cost + lb_here
        if node_lb >= best_cost:
            return

        # Choose uncovered column with fewest covering rows (break ties by min weight)
        best_cb = 0
        best_crows: list[int] = []
        best_key = (10**9, 0)
        tmp = r_uncov
        while tmp:
            cb = tmp & -tmp
            tmp ^= cb
            crows = [r for r in r_rows if row_masks[r] & cb]
            if not crows:
                return
            key = (len(crows), -min(weights[r] for r in crows))
            if key < best_key:
                best_key = key
                best_cb = cb
                best_crows = crows

        # Order branching rows by best weight / uncovered coverage ratio
        best_crows.sort(
            key=lambda r: (weights[r] / max(1, (row_masks[r] & r_uncov).bit_count()), r)
        )
        avail = set(r_rows)
        for r in best_crows:
            if aborted:
                open_min_lb = min(open_min_lb, node_lb)
                return
            if r not in avail:
                continue
            avail.remove(r)
            search(
                sorted(avail),
                r_uncov & ~row_masks[r],
                picked + [r],
                picked_cost + weights[r],
            )
            if best_cost <= root_lb:
                return

    search(root_rows, col_mask, list(base_picked), base_cost)

    if aborted:
        valid_lb = max(root_lb, min(best_cost, open_min_lb))
        optimal = valid_lb >= best_cost
    else:
        valid_lb = best_cost
        optimal = True

    return (
        sorted(best_sol),
        best_cost,
        valid_lb,
        best_cost,
        optimal,
        nodes,
        base_cost + lb_indep,
        base_cost + lb_lag,
    )


def solve_cover(
    row_masks: Sequence[int],
    weights: Sequence[int],
    n_cols: int,
    *,
    method: str = "auto",
    time_limit: float = 10.0,
    node_limit: int = 200_000,
    petrick_row_limit: int = 24,
    petrick_product_limit: int = 20_000,
) -> CoverResult:
    """Solve weighted set cover using the specified strategy.

    method ∈ {'auto', 'petrick', 'bnb', 'greedy'}.
    """
    t0 = time.perf_counter()
    if n_cols == 0:
        return CoverResult(
            selected=(),
            cost=0,
            lower_bound=0,
            upper_bound=0,
            optimal=True,
            method=method if method != "auto" else "trivial",
            nodes=0,
            essentials=(),
            alternatives=((),),
            reduction_log=("Không có cột nào cần phủ",),
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        )

    full_cols = (1 << n_cols) - 1
    log: list[str] = []
    core_rows, core_cols, essentials, feasible = reduce_table(
        row_masks, weights, list(range(len(row_masks))), full_cols, record_log=True, log=log
    )
    if not feasible:
        raise ValueError("Bảng phủ vô nghiệm: tồn tại minterm không được hàng nào phủ")

    ess_cost = sum(weights[r] for r in essentials)
    if core_cols == 0:
        sol = tuple(sorted(essentials))
        return CoverResult(
            selected=sol,
            cost=ess_cost,
            lower_bound=ess_cost,
            upper_bound=ess_cost,
            optimal=True,
            method="reduction",
            nodes=0,
            essentials=tuple(sorted(essentials)),
            alternatives=(sol,),
            reduction_log=tuple(log),
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            lb_root_indep=ess_cost,
            lb_root_lagrangian=ess_cost,
        )

    chosen_method = method.lower().strip()
    if chosen_method == "greedy":
        g_rows, g_cost = greedy_cover(row_masks, weights, n_cols, col_mask=core_cols, active_rows=core_rows)
        sol = tuple(sorted(list(essentials) + g_rows))
        lb_ind = ess_cost + independent_set_lb(row_masks, weights, core_rows, core_cols)
        lb_lag, _ = lagrangian_lb(row_masks, weights, core_rows, core_cols, g_cost, max_iters=120)
        total_lb = max(lb_ind, ess_cost + lb_lag)
        total_cost = ess_cost + g_cost
        return CoverResult(
            selected=sol,
            cost=total_cost,
            lower_bound=min(total_lb, total_cost),
            upper_bound=total_cost,
            optimal=total_lb >= total_cost,
            method="greedy",
            nodes=0,
            essentials=tuple(sorted(essentials)),
            alternatives=(sol,),
            reduction_log=tuple(log),
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            lb_root_indep=lb_ind,
            lb_root_lagrangian=ess_cost + lb_lag,
        )

    if chosen_method in ("auto", "petrick") and len(core_rows) <= petrick_row_limit:
        alts = petrick_all_min(
            row_masks, weights, core_rows, core_cols, max_products=petrick_product_limit
        )
        if alts is not None:
            full_alts = [tuple(sorted(list(essentials) + a)) for a in alts]
            full_alts.sort()
            best = full_alts[0]
            best_cost = sum(weights[r] for r in best)
            return CoverResult(
                selected=best,
                cost=best_cost,
                lower_bound=best_cost,
                upper_bound=best_cost,
                optimal=True,
                method="petrick",
                nodes=0,
                essentials=tuple(sorted(essentials)),
                alternatives=tuple(full_alts),
                reduction_log=tuple(log),
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                lb_root_indep=best_cost,
                lb_root_lagrangian=best_cost,
            )
        if chosen_method == "petrick":
            log.append("Petrick vượt giới hạn tích — tự động chuyển sang nhánh cận")

    # Branch & Bound fallback or explicit
    sol_list, cost, lb, ub, opt, nodes, lb_ind, lb_lag = branch_and_bound(
        row_masks,
        weights,
        core_rows,
        core_cols,
        time_limit=time_limit,
        node_limit=node_limit,
        base_picked=essentials,
    )
    sol = tuple(sol_list)
    return CoverResult(
        selected=sol,
        cost=cost,
        lower_bound=lb,
        upper_bound=ub,
        optimal=opt,
        method="bnb",
        nodes=nodes,
        essentials=tuple(sorted(essentials)),
        alternatives=(sol,),
        reduction_log=tuple(log),
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        lb_root_indep=lb_ind,
        lb_root_lagrangian=lb_lag,
    )
