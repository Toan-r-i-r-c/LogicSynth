"""SOP, POS, and multi-output Boolean minimization (Sections 3.1, 4.3.5, 4.4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .boolfunc import BoolFunc, MultiBoolFunc
from .cover import CoverResult, solve_cover
from .cube import Cube
from .qm import QMColumn, prime_implicants, qm_steps


@dataclass(frozen=True)
class MinimizeResult:
    """Result of minimizing a single-output Boolean function (SOP or POS)."""

    func: BoolFunc
    form: str  # 'SOP' or 'POS'
    cubes: tuple[Cube, ...]
    expression: str
    alternatives: tuple[tuple[Cube, ...], ...]
    alternative_expressions: tuple[str, ...]
    primes: tuple[Cube, ...]
    essential_indices: tuple[int, ...]
    selected_indices: tuple[int, ...]
    cover_matrix: tuple[tuple[int, ...], ...]  # rows x cols (0/1)
    on_minterms: tuple[int, ...]
    qm_columns: tuple[QMColumn, ...]
    cover: CoverResult
    literals: int
    terms: int
    canonical_literals: int
    canonical_terms: int
    is_constant: str | None = None  # '0', '1', or None


@dataclass(frozen=True)
class MOPrime:
    """Multi-output prime implicant with output-tag bitmask (Proposition 4.10)."""

    cube: Cube
    tag_mask: int  # bit j = 1 iff cube ⊆ ON_j ∪ DC_j


@dataclass(frozen=True)
class MultiMinimizeResult:
    """Result of multi-output minimization with shared product terms."""

    func: MultiBoolFunc
    form: str
    shared_cubes: tuple[Cube, ...]
    shared_tags: tuple[int, ...]
    per_output_cubes: tuple[tuple[Cube, ...], ...]
    per_output_expressions: tuple[str, ...]
    per_output_results: tuple[MinimizeResult, ...]
    shared_gate_count: int
    shared_literals: int
    independent_gate_count: int
    independent_literals: int
    used_sharing: bool
    optimal: bool
    strategy: str


def format_sop(cubes: Sequence[Cube], var_names: Sequence[str], *, use_prime: bool = True) -> str:
    """Format a list of cubes as a sum-of-products string."""
    if not cubes:
        return "0"
    if any(c.literals() == 0 for c in cubes):
        return "1"
    terms = [c.to_expr(var_names, use_prime=use_prime) for c in cubes]
    return " + ".join(terms)


def format_pos(cubes: Sequence[Cube], var_names: Sequence[str], *, use_prime: bool = True) -> str:
    """Format cubes (from f_bar) as a product-of-sums string via De Morgan."""
    if not cubes:
        return "1"
    if any(c.literals() == 0 for c in cubes):
        return "0"
    clauses = [c.to_pos_clause(var_names, use_prime=use_prime) for c in cubes]
    return "".join(clauses) if len(clauses) > 1 else clauses[0][1:-1] if clauses[0].startswith("(") and clauses[0].endswith(")") else clauses[0]


def minimize_sop(
    func: BoolFunc,
    *,
    method: str = "auto",
    time_limit: float = 10.0,
    include_steps: bool = True,
) -> MinimizeResult:
    """Minimize f into minimum SOP using exact lexicographic weights (Lemma 4.8)."""
    on_list = func.on_indices()
    canonical_terms = len(on_list)
    canonical_literals = canonical_terms * func.n

    # Handle constant 0 / 1 functions
    if func.on_mask == 0:
        cov = CoverResult(
            selected=(), cost=0, lower_bound=0, upper_bound=0, optimal=True, method="constant"
        )
        return MinimizeResult(
            func=func,
            form="SOP",
            cubes=(),
            expression="0",
            alternatives=((),),
            alternative_expressions=("0",),
            primes=(),
            essential_indices=(),
            selected_indices=(),
            cover_matrix=(),
            on_minterms=(),
            qm_columns=(),
            cover=cov,
            literals=0,
            terms=0,
            canonical_literals=0,
            canonical_terms=0,
            is_constant="0",
        )

    if func.off_mask == 0:
        one_cube = Cube(0, 0)
        cov = CoverResult(
            selected=(0,), cost=1, lower_bound=1, upper_bound=1, optimal=True, method="constant", essentials=(0,), alternatives=((0,),)
        )
        return MinimizeResult(
            func=func,
            form="SOP",
            cubes=(one_cube,),
            expression="1",
            alternatives=((one_cube,),),
            alternative_expressions=("1",),
            primes=(one_cube,),
            essential_indices=(0,),
            selected_indices=(0,),
            cover_matrix=tuple(),
            on_minterms=tuple(on_list),
            qm_columns=(),
            cover=cov,
            literals=0,
            terms=1,
            canonical_literals=canonical_literals,
            canonical_terms=canonical_terms,
            is_constant="1",
        )

    if include_steps and func.n <= 10:
        qm_cols, primes = qm_steps(func.n, func.on_mask, func.dc_mask)
    else:
        qm_cols = []
        primes = prime_implicants(func.n, func.on_mask, func.dc_mask)

    # Build prime implicant cover table: rows = primes, cols = ON minterms
    col_pos = {m: idx for idx, m in enumerate(on_list)}
    n_cols = len(on_list)
    row_masks: list[int] = []
    matrix: list[tuple[int, ...]] = []
    build_matrix = len(primes) <= 64 and n_cols <= 64

    for p in primes:
        rmask = 0
        # Fast cover via intersecting cube mask with on_mask
        if func.n <= 12:
            hit = p.cover_mask(func.n) & func.on_mask
            while hit:
                lsb = hit & -hit
                m = lsb.bit_length() - 1
                rmask |= 1 << col_pos[m]
                hit ^= lsb
        else:
            for j, m in enumerate(on_list):
                if p.covers_point(m):
                    rmask |= 1 << j
        row_masks.append(rmask)
        if build_matrix:
            matrix.append(tuple(1 if (rmask >> j) & 1 else 0 for j in range(n_cols)))

    # Lexicographic weights w(K) = W * lit(K) + 1, W = |P| + 1
    big_w = len(primes) + 1
    weights = [big_w * p.literals() + 1 for p in primes]

    cov = solve_cover(row_masks, weights, n_cols, method=method, time_limit=time_limit)
    selected_cubes = tuple(primes[i] for i in cov.selected)
    expr = format_sop(selected_cubes, func.var_names)

    alts_cubes = tuple(tuple(primes[i] for i in alt) for alt in cov.alternatives)
    alts_expr = tuple(format_sop(ac, func.var_names) for ac in alts_cubes)

    # Decode literal & term counts directly from selected cubes
    lits = sum(c.literals() for c in selected_cubes)
    terms = len(selected_cubes)

    # Decode cover lower bound into literal lower bound: floor(LB / W)
    lit_lb = cov.lower_bound // big_w if cov.lower_bound > 0 else 0
    adj_cov = CoverResult(
        selected=cov.selected,
        cost=lits,
        lower_bound=lits if cov.optimal else lit_lb,
        upper_bound=lits,
        optimal=cov.optimal,
        method=cov.method,
        nodes=cov.nodes,
        essentials=cov.essentials,
        alternatives=cov.alternatives,
        reduction_log=cov.reduction_log,
        elapsed_ms=cov.elapsed_ms,
        lb_root_indep=cov.lb_root_indep // big_w if cov.lb_root_indep > 0 else 0,
        lb_root_lagrangian=cov.lb_root_lagrangian // big_w if cov.lb_root_lagrangian > 0 else 0,
    )

    return MinimizeResult(
        func=func,
        form="SOP",
        cubes=selected_cubes,
        expression=expr,
        alternatives=alts_cubes,
        alternative_expressions=alts_expr,
        primes=tuple(primes),
        essential_indices=cov.essentials,
        selected_indices=cov.selected,
        cover_matrix=tuple(matrix),
        on_minterms=tuple(on_list),
        qm_columns=tuple(qm_cols),
        cover=adj_cov,
        literals=lits,
        terms=terms,
        canonical_literals=canonical_literals,
        canonical_terms=canonical_terms,
    )


def minimize_pos(
    func: BoolFunc,
    *,
    method: str = "auto",
    time_limit: float = 10.0,
    include_steps: bool = True,
) -> MinimizeResult:
    """Minimize f into minimum POS via De Morgan on f_bar = (OFF, DC) (Corollary 4.9)."""
    comp_res = minimize_sop(
        func.complement(),
        method=method,
        time_limit=time_limit,
        include_steps=include_steps,
    )
    pos_expr = format_pos(comp_res.cubes, func.var_names)
    alt_exprs = tuple(format_pos(ac, func.var_names) for ac in comp_res.alternatives)
    off_list = func.off_indices()
    return MinimizeResult(
        func=func,
        form="POS",
        cubes=comp_res.cubes,
        expression=pos_expr,
        alternatives=comp_res.alternatives,
        alternative_expressions=alt_exprs,
        primes=comp_res.primes,
        essential_indices=comp_res.essential_indices,
        selected_indices=comp_res.selected_indices,
        cover_matrix=comp_res.cover_matrix,
        on_minterms=comp_res.on_minterms,
        qm_columns=comp_res.qm_columns,
        cover=comp_res.cover,
        literals=comp_res.literals,
        terms=comp_res.terms,
        canonical_literals=len(off_list) * func.n,
        canonical_terms=len(off_list),
        is_constant=None if comp_res.is_constant is None else ("1" if comp_res.is_constant == "0" else "0"),
    )


def multi_output_primes(func: MultiBoolFunc) -> list[MOPrime]:
    """Generate all multi-output prime implicants (MO-primes, Proposition 4.10)."""
    n = func.n
    m = func.m
    full_care = (1 << n) - 1

    # Level 0: minterms with non-empty output tag T(sigma)
    current: dict[tuple[int, int], int] = {}
    care_union = 0
    for f in func.outputs:
        care_union |= f.on_mask | f.dc_mask
    tmp = care_union
    while tmp:
        lsb = tmp & -tmp
        mt = lsb.bit_length() - 1
        tmp ^= lsb
        tag = 0
        for j, f in enumerate(func.outputs):
            if (f.on_mask | f.dc_mask) & lsb:
                tag |= 1 << j
        if tag:
            current[(full_care, mt)] = tag

    mo_primes: list[MOPrime] = []
    while current:
        by_care: dict[int, dict[int, int]] = {}
        for (care, v), tag in current.items():
            by_care.setdefault(care, {})[v] = tag

        next_level: dict[tuple[int, int], int] = {}
        suppressed: set[tuple[int, int]] = set()
        for care, vmap in by_care.items():
            bits: list[int] = []
            t = care
            while t:
                b = t & -t
                bits.append(b)
                t ^= b
            for v, tag_v in vmap.items():
                for b in bits:
                    if not (v & b):
                        partner = v | b
                        if partner in vmap:
                            tag_p = vmap[partner]
                            inter = tag_v & tag_p
                            if inter:
                                nc = care & ~b
                                next_level[(nc, v)] = inter
                                if inter == tag_v:
                                    suppressed.add((care, v))
                                if inter == tag_p:
                                    suppressed.add((care, partner))

        for (care, v), tag in current.items():
            if (care, v) not in suppressed:
                mo_primes.append(MOPrime(Cube(care, v), tag))

        current = next_level

    mo_primes.sort(key=lambda mp: (mp.cube.literals(), -mp.tag_mask.bit_count(), -mp.cube.care, mp.cube.value))
    return mo_primes


def minimize_multi(
    func: MultiBoolFunc,
    *,
    form: str = "SOP",
    method: str = "auto",
    time_limit: float = 10.0,
) -> MultiMinimizeResult:
    """Minimize a multi-output function, comparing shared MO-prime vs independent."""
    upper_form = form.upper()
    indep_results = tuple(
        (minimize_sop if upper_form == "SOP" else minimize_pos)(
            f, method=method, time_limit=time_limit, include_steps=(func.m <= 4)
        )
        for f in func.outputs
    )
    indep_unique_cubes: set[Cube] = set()
    for r in indep_results:
        for c in r.cubes:
            if c.literals() > 0:
                indep_unique_cubes.add(c)
    indep_gates = len(indep_unique_cubes)
    indep_lits = sum(r.literals for r in indep_results)

    if func.m == 1 or upper_form == "POS" or func.n > 10:
        per_cubes = tuple(r.cubes for r in indep_results)
        per_exprs = tuple(r.expression for r in indep_results)
        shared_list = sorted(indep_unique_cubes, key=lambda c: (c.literals(), -c.care, c.value))
        tags = []
        for c in shared_list:
            t = 0
            for j, r in enumerate(indep_results):
                if c in r.cubes:
                    t |= 1 << j
            tags.append(t)
        return MultiMinimizeResult(
            func=func,
            form=upper_form,
            shared_cubes=tuple(shared_list),
            shared_tags=tuple(tags),
            per_output_cubes=per_cubes,
            per_output_expressions=per_exprs,
            per_output_results=indep_results,
            shared_gate_count=indep_gates,
            shared_literals=indep_lits,
            independent_gate_count=indep_gates,
            independent_literals=indep_lits,
            used_sharing=False,
            optimal=all(r.cover.optimal for r in indep_results),
            strategy="independent",
        )

    # Multi-output prime implicants covering (Problem P2)
    mo_ps = multi_output_primes(func)
    columns: list[tuple[int, int]] = []  # (output_idx, minterm)
    for j, f in enumerate(func.outputs):
        for m in f.on_indices():
            columns.append((j, m))

    if not columns or not mo_ps or len(columns) > 256 or len(mo_ps) > 512:
        # Fallback cleanly to independent results with cube sharing
        shared_list = sorted(indep_unique_cubes, key=lambda c: (c.literals(), -c.care, c.value))
        tags = []
        for c in shared_list:
            t = 0
            for j, r in enumerate(indep_results):
                if c in r.cubes:
                    t |= 1 << j
            tags.append(t)
        return MultiMinimizeResult(
            func=func,
            form="SOP",
            shared_cubes=tuple(shared_list),
            shared_tags=tuple(tags),
            per_output_cubes=tuple(r.cubes for r in indep_results),
            per_output_expressions=tuple(r.expression for r in indep_results),
            per_output_results=indep_results,
            shared_gate_count=indep_gates,
            shared_literals=indep_lits,
            independent_gate_count=indep_gates,
            independent_literals=indep_lits,
            used_sharing=False,
            optimal=all(r.cover.optimal for r in indep_results),
            strategy="independent",
        )

    col_index = {pair: idx for idx, pair in enumerate(columns)}
    row_masks: list[int] = []
    weights: list[int] = []
    for mp in mo_ps:
        rmask = 0
        for j in range(func.m):
            if not ((mp.tag_mask >> j) & 1):
                continue
            hit = mp.cube.cover_mask(func.n) & func.outputs[j].on_mask
            while hit:
                lsb = hit & -hit
                m = lsb.bit_length() - 1
                rmask |= 1 << col_index[(j, m)]
                hit ^= lsb
        row_masks.append(rmask)
        weights.append(mp.cube.literals() + 1)

    cov = solve_cover(row_masks, weights, len(columns), method=method, time_limit=time_limit)
    chosen_mps = [mo_ps[i] for i in cov.selected]

    # Secondary per-output covering over chosen shared gates
    per_cubes_list: list[tuple[Cube, ...]] = []
    per_exprs_list: list[str] = []
    shared_lits = 0
    for j, f in enumerate(func.outputs):
        on_j = f.on_indices()
        if not on_j:
            per_cubes_list.append(())
            per_exprs_list.append("0")
            continue
        if f.off_mask == 0:
            one = Cube(0, 0)
            per_cubes_list.append((one,))
            per_exprs_list.append("1")
            continue
        avail = [mp.cube for mp in chosen_mps if (mp.tag_mask >> j) & 1]
        c_pos = {m: idx for idx, m in enumerate(on_j)}
        rm = []
        for c in avail:
            mask = 0
            hit = c.cover_mask(func.n) & f.on_mask
            while hit:
                lsb = hit & -hit
                m = lsb.bit_length() - 1
                mask |= 1 << c_pos[m]
                hit ^= lsb
            rm.append(mask)
        sub_cov = solve_cover(rm, [1] * len(avail), len(on_j), method="auto", time_limit=2.0)
        picked = tuple(avail[i] for i in sub_cov.selected)
        per_cubes_list.append(picked)
        per_exprs_list.append(format_sop(picked, func.var_names))
        shared_lits += sum(c.literals() for c in picked)

    # Keep the option with fewer shared AND gates (tie-break: fewer literals)
    shared_gate_count = len([mp for mp in chosen_mps if mp.cube.literals() > 0])
    shared_unique_lits = sum(mp.cube.literals() for mp in chosen_mps)
    indep_unique_lits = sum(c.literals() for c in indep_unique_cubes)

    use_shared = (shared_gate_count, shared_unique_lits, shared_lits) < (
        indep_gates,
        indep_unique_lits,
        indep_lits,
    )
    if use_shared:
        return MultiMinimizeResult(
            func=func,
            form="SOP",
            shared_cubes=tuple(mp.cube for mp in chosen_mps),
            shared_tags=tuple(mp.tag_mask for mp in chosen_mps),
            per_output_cubes=tuple(per_cubes_list),
            per_output_expressions=tuple(per_exprs_list),
            per_output_results=indep_results,
            shared_gate_count=shared_gate_count,
            shared_literals=shared_unique_lits,
            independent_gate_count=indep_gates,
            independent_literals=indep_unique_lits,
            used_sharing=True,
            optimal=cov.optimal,
            strategy="mo_prime",
        )

    shared_list = sorted(indep_unique_cubes, key=lambda c: (c.literals(), -c.care, c.value))
    tags = []
    for c in shared_list:
        t = 0
        for j, r in enumerate(indep_results):
            if c in r.cubes:
                t |= 1 << j
        tags.append(t)
    return MultiMinimizeResult(
        func=func,
        form="SOP",
        shared_cubes=tuple(shared_list),
        shared_tags=tuple(tags),
        per_output_cubes=tuple(r.cubes for r in indep_results),
        per_output_expressions=tuple(r.expression for r in indep_results),
        per_output_results=indep_results,
        shared_gate_count=indep_gates,
        shared_literals=indep_unique_lits,
        independent_gate_count=indep_gates,
        independent_literals=indep_unique_lits,
        used_sharing=False,
        optimal=all(r.cover.optimal for r in indep_results),
        strategy="independent_shared_dedup",
    )
