"""Exhaustive bit-parallel equivalence verification (Proposition 4.12)."""

from __future__ import annotations

from .boolfunc import BoolFunc, MultiBoolFunc
from .cube import Cube
from .netlist import Netlist, simulate_netlist_bits


def verify_function(
    func: BoolFunc,
    cubes: list[Cube] | tuple[Cube, ...],
    *,
    form: str = "SOP",
) -> dict[str, object]:
    """Verify a SOP or POS cube list against func over all 2^n points."""
    full = func.full_mask
    if form.upper() == "SOP":
        eval_mask = 0
        for c in cubes:
            eval_mask |= c.cover_mask(func.n)
    else:
        # POS cubes cover f_bar = 0
        off_eval = 0
        for c in cubes:
            off_eval |= c.cover_mask(func.n)
        eval_mask = full ^ off_eval

    mismatch = (eval_mask ^ func.on_mask) & ~func.dc_mask & full
    ok = mismatch == 0
    counterexample = None
    if not ok:
        counterexample = (mismatch & -mismatch).bit_length() - 1
    return {
        "verified": ok,
        "checked_points": 1 << func.n,
        "counterexample": counterexample,
    }


def verify_netlist(
    multi_func: MultiBoolFunc,
    net: Netlist,
) -> dict[str, object]:
    """Exhaustively verify every output of net against multi_func (2^n points)."""
    sims = simulate_netlist_bits(net)
    per_output: dict[str, bool] = {}
    all_ok = True
    first_ce: dict[str, int] | None = None

    for f in multi_func.outputs:
        if f.name not in sims:
            per_output[f.name] = False
            all_ok = False
            continue
        ev = sims[f.name]
        mismatch = (ev ^ f.on_mask) & ~f.dc_mask & f.full_mask
        ok = mismatch == 0
        per_output[f.name] = ok
        if not ok:
            all_ok = False
            if first_ce is None:
                first_ce = {
                    "output": f.name,
                    "minterm": (mismatch & -mismatch).bit_length() - 1,
                }

    return {
        "verified": all_ok,
        "library": net.library,
        "checked_points": 1 << multi_func.n,
        "total_pairs": (1 << multi_func.n) * multi_func.m,
        "per_output": per_output,
        "counterexample": first_ce,
    }
