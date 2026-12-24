"""Pure dict -> dict service handlers shared by FastAPI and Pyodide (Section 5.1, 5.4)."""

from __future__ import annotations

import json
import math
import random
import time
from typing import Any, Mapping

from logicsynth import (
    BoolFunc,
    MultiBoolFunc,
    ParseError,
    __version__,
    build_multi_netlist,
    detect_static1_hazards,
    map_netlist,
    minimize_multi,
    netlist_stats,
    parse_multi_expression,
    parse_pla,
    prime_implicants,
    prime_implicants_naive,
    render_kmap_svg,
    render_schematic_svg,
    render_waveform_svg,
    simulate_transition,
    to_testbench,
    to_verilog,
    verify_netlist,
)
from logicsynth.boolfunc import MAX_VARS, default_var_names, parse_index_list
from logicsynth.hazard import minimize_hazard_free
from logicsynth.netlist import DEFAULT_COSTS
from logicsynth.qm import threshold_family_mask


class BadRequestError(ValueError):
    """Structured client input error mapped to HTTP 400."""


def _parse_var_names(raw: Any, n: int) -> tuple[str, ...]:
    if not raw:
        return default_var_names(n)
    if isinstance(raw, str):
        names = [x.strip() for x in raw.replace(";", ",").split(",") if x.strip()]
        if len(names) == 1 and len(names[0]) == n and names[0].isalpha():
            names = list(names[0])
    elif isinstance(raw, (list, tuple)):
        names = [str(x).strip() for x in raw if str(x).strip()]
    else:
        raise BadRequestError("Danh sách tên biến không hợp lệ")
    if not names:
        return default_var_names(n)
    if len(names) != n:
        raise BadRequestError(f"Cần đúng {n} tên biến, nhận được {len(names)} ({', '.join(names)})")
    if len(set(names)) != n:
        raise BadRequestError("Tên biến bị trùng lặp")
    return tuple(names)


def _parse_input_func(payload: Mapping[str, Any]) -> MultiBoolFunc:
    mode = str(payload.get("mode", "minterms")).lower().strip()
    if mode not in ("minterms", "maxterms", "truth", "expr", "pla"):
        raise BadRequestError(f"Chế độ nhập không hợp lệ: {mode!r}")

    if mode in ("minterms", "maxterms"):
        try:
            n = int(payload.get("n", 4))
        except (TypeError, ValueError) as exc:
            raise BadRequestError("Số biến n phải là số nguyên") from exc
        if not (1 <= n <= MAX_VARS):
            raise BadRequestError(f"Số biến n phải nằm trong [1, {MAX_VARS}]")
        vnames = _parse_var_names(payload.get("var_names"), n)
        terms_raw = str(payload.get("terms", payload.get("minterms", "")))
        dc_raw = str(payload.get("dont_cares", payload.get("dc", "")))
        try:
            terms = parse_index_list(terms_raw, n)
            dcs = parse_index_list(dc_raw, n)
            if mode == "minterms":
                bf = BoolFunc.from_minterms(n, terms, dcs, var_names=vnames, name=str(payload.get("name", "f") or "f"))
            else:
                bf = BoolFunc.from_maxterms(n, terms, dcs, var_names=vnames, name=str(payload.get("name", "f") or "f"))
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        return MultiBoolFunc(n=n, var_names=vnames, outputs=(bf,))

    if mode == "truth":
        truth_str = str(payload.get("truth", ""))
        if not truth_str.strip():
            raise BadRequestError("Bảng chân lý không được để trống")
        try:
            tmp = BoolFunc.from_truth_string(truth_str, name=str(payload.get("name", "f") or "f"))
            vnames = _parse_var_names(payload.get("var_names"), tmp.n)
            bf = BoolFunc(n=tmp.n, on_mask=tmp.on_mask, dc_mask=tmp.dc_mask, var_names=vnames, name=tmp.name)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        return MultiBoolFunc(n=bf.n, var_names=bf.var_names, outputs=(bf,))

    if mode == "expr":
        expr_text = str(payload.get("expr", ""))
        single_letter = bool(payload.get("single_letter", False))
        raw_vnames = payload.get("var_names")
        vnames_arg = None
        if raw_vnames:
            if isinstance(raw_vnames, str):
                vnames_arg = [x.strip() for x in raw_vnames.split(",") if x.strip()]
            elif isinstance(raw_vnames, (list, tuple)):
                vnames_arg = [str(x).strip() for x in raw_vnames if str(x).strip()]
        try:
            return parse_multi_expression(expr_text, var_names=vnames_arg, single_letter=single_letter)
        except (ParseError, ValueError) as exc:
            raise BadRequestError(str(exc)) from exc

    # PLA mode
    pla_text = str(payload.get("pla", ""))
    if not pla_text.strip():
        raise BadRequestError("Nội dung PLA không được để trống")
    try:
        return parse_pla(pla_text)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc


def _parse_costs(raw: Any) -> dict[str, tuple[float, float]] | None:
    if not raw or not isinstance(raw, Mapping):
        return None
    out: dict[str, tuple[float, float]] = dict(DEFAULT_COSTS)
    for k, v in raw.items():
        gate = str(k).upper()
        if isinstance(v, (list, tuple)) and len(v) == 2:
            try:
                a, b = float(v[0]), float(v[1])
                if a < 0 or b < 0 or math.isnan(a) or math.isnan(b):
                    raise BadRequestError(f"Chi phí cổng {gate} phải là số không âm")
                out[gate] = (a, b)
            except (TypeError, ValueError) as exc:
                raise BadRequestError(f"Chi phí cổng {gate} không hợp lệ") from exc
    return out


def handle_health(_: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {"status": "ok", "version": __version__, "engine": "logicsynth"}


def handle_synthesize(payload: Mapping[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not isinstance(payload, Mapping):
        raise BadRequestError("Dữ liệu yêu cầu phải là đối tượng JSON")

    multi = _parse_input_func(payload)
    form = str(payload.get("form", "SOP")).upper().strip()
    if form not in ("SOP", "POS"):
        raise BadRequestError("Dạng biểu thức phải là SOP hoặc POS")

    method = str(payload.get("method", "auto")).lower().strip()
    if method not in ("auto", "petrick", "bnb", "greedy"):
        raise BadRequestError("Phương pháp phủ phải là auto, petrick, bnb hoặc greedy")

    library = str(payload.get("library", "NAND")).upper().strip()
    if library not in ("AON", "NAND", "NOR"):
        raise BadRequestError("Thư viện cổng phải là AON, NAND hoặc NOR")

    max_fanin_raw = payload.get("max_fanin")
    max_fanin: int | None = None
    if max_fanin_raw not in (None, "", 0, "0"):
        try:
            max_fanin = int(max_fanin_raw)
            if max_fanin < 2 or max_fanin > 16:
                raise BadRequestError("fan-in tối đa phải nằm trong [2, 16] hoặc để trống")
        except (TypeError, ValueError) as exc:
            raise BadRequestError("fan-in tối đa phải là số nguyên") from exc

    time_limit_raw = payload.get("time_limit", 5.0)
    try:
        time_limit = max(0.2, min(20.0, float(time_limit_raw)))
    except (TypeError, ValueError):
        time_limit = 5.0

    do_hazard = bool(payload.get("hazard", True))
    costs = _parse_costs(payload.get("cost"))

    mres = minimize_multi(multi, form=form, method=method, time_limit=time_limit)

    # Build netlists for all 3 libraries so UI can compare transistor cost instantly
    out_map = {f.name: cubes for f, cubes in zip(multi.outputs, mres.per_output_cubes)}
    aon_net = build_multi_netlist(multi.var_names, out_map, form=form)
    lib_stats: dict[str, dict[str, Any]] = {}
    mapped_net = aon_net
    for lib_name in ("AON", "NAND", "NOR"):
        mn = map_netlist(aon_net, library=lib_name, max_fanin=max_fanin)
        lib_stats[lib_name] = netlist_stats(mn, costs=costs)
        if lib_name == library:
            mapped_net = mn

    ver = verify_netlist(multi, mapped_net)
    schematic_svg = render_schematic_svg(mapped_net)
    verilog_code = to_verilog(mapped_net)
    tb_code = to_testbench(multi)

    # Per-output rich details
    outputs_data: list[dict[str, Any]] = []
    for f, cubes, expr, pr in zip(
        multi.outputs,
        mres.per_output_cubes,
        mres.per_output_expressions,
        mres.per_output_results,
    ):
        kmap_svg = render_kmap_svg(f, pr.cubes, form=form) if f.n <= 6 else None
        ess_set = set(pr.essential_indices)
        sel_set = set(pr.selected_indices)

        # Serialize QM steps
        qm_data = []
        for col in pr.qm_columns:
            groups = []
            for ones_count, entries in col.groups.items():
                groups.append(
                    {
                        "ones": ones_count,
                        "entries": [
                            {
                                "pattern": e.pattern,
                                "minterms": list(e.minterms),
                                "merged": e.merged,
                                "is_prime": e.is_prime,
                            }
                            for e in entries
                        ],
                    }
                )
            qm_data.append(
                {
                    "round": col.round_index,
                    "literals": col.literals,
                    "groups": groups,
                }
            )

        # Serialize prime implicants & cover table
        prime_rows = []
        for idx, p in enumerate(pr.primes):
            row_expr = p.to_expr(f.var_names) if form == "SOP" else p.to_pos_clause(f.var_names)
            prime_rows.append(
                {
                    "index": idx,
                    "pattern": p.to_pattern(f.n),
                    "expr": row_expr,
                    "literals": p.literals(),
                    "essential": idx in ess_set,
                    "selected": idx in sel_set,
                }
            )

        # Static-1 hazard analysis (for SOP and n <= 8)
        hazard_info: dict[str, Any] | None = None
        if do_hazard and form == "SOP" and f.n <= 8:
            hf = minimize_hazard_free(f, cubes, method=method, time_limit=min(3.0, time_limit))
            hazard_info = {
                "has_hazard": hf.has_hazard,
                "hazard_count": len(hf.hazards),
                "hazards": [
                    {
                        "a": h.a,
                        "b": h.b,
                        "a_bits": h.a_bits,
                        "b_bits": h.b_bits,
                        "var_name": h.var_name,
                    }
                    for h in hf.hazards[:40]
                ],
                "hazard_free_expression": hf.hazard_free_expression,
                "hazard_free_literals": hf.literals,
                "hazard_free_terms": hf.terms,
                "hazard_free_cubes": [c.to_pattern(f.n) for c in hf.hazard_free_cubes],
                "added_terms": [c.to_expr(f.var_names) for c in hf.added_cubes],
                "optimal": hf.optimal,
            }

        outputs_data.append(
            {
                "name": f.name,
                "expression": expr,
                "canonical_expression_minterms": f.on_indices()[:64],
                "on_count": f.on_count,
                "dc_count": f.dc_count,
                "off_count": f.off_count,
                "literals": pr.literals,
                "terms": pr.terms,
                "canonical_literals": pr.canonical_literals,
                "canonical_terms": pr.canonical_terms,
                "optimal": pr.cover.optimal,
                "method": pr.cover.method,
                "nodes": pr.cover.nodes,
                "lower_bound": pr.cover.lower_bound,
                "upper_bound": pr.cover.upper_bound,
                "gap_percent": round(pr.cover.gap_ratio * 100.0, 2),
                "lb_root_indep": pr.cover.lb_root_indep,
                "lb_root_lagrangian": pr.cover.lb_root_lagrangian,
                "alternatives": list(pr.alternative_expressions),
                "reduction_log": [
                    __import__("re").sub(
                        r"hàng (\d+)",
                        lambda m: f"P{int(m.group(1)) + 1}",
                        line,
                    )
                    for line in pr.cover.reduction_log
                ],
                "cover_elapsed_ms": round(pr.cover.elapsed_ms, 3),
                "kmap_svg": kmap_svg,
                "qm_columns": qm_data,
                "primes": prime_rows,
                "cover_matrix": [list(r) for r in pr.cover_matrix],
                "on_minterms": list(pr.on_minterms),
                "hazard": hazard_info,
                "cubes_patterns": [c.to_pattern(f.n) for c in cubes],
                "truth_string": f.truth_string() if f.n <= 8 else None,
            }
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "ok": True,
        "n": multi.n,
        "m": multi.m,
        "var_names": list(multi.var_names),
        "output_names": list(multi.output_names),
        "form": form,
        "library": library,
        "max_fanin": max_fanin,
        "elapsed_ms": round(elapsed_ms, 2),
        "multi": {
            "shared_gate_count": mres.shared_gate_count,
            "shared_literals": mres.shared_literals,
            "independent_gate_count": mres.independent_gate_count,
            "independent_literals": mres.independent_literals,
            "used_sharing": mres.used_sharing,
            "strategy": mres.strategy,
            "optimal": mres.optimal,
            "shared_terms": [
                {
                    "pattern": c.to_pattern(multi.n),
                    "expr": c.to_expr(multi.var_names),
                    "outputs": [
                        multi.output_names[j]
                        for j in range(multi.m)
                        if (tag >> j) & 1
                    ],
                }
                for c, tag in zip(mres.shared_cubes, mres.shared_tags)
            ],
        },
        "outputs": outputs_data,
        "circuit": {
            "library": library,
            "stats": lib_stats[library],
            "comparison": lib_stats,
            "schematic_svg": schematic_svg,
            "verilog": verilog_code,
            "testbench": tb_code,
            "gate_count": len(mapped_net.gates),
        },
        "verified": ver,
    }


def handle_simulate(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Simulate a single-input transition with unit gate delay (Figure 6.4)."""
    if not isinstance(payload, Mapping):
        raise BadRequestError("Dữ liệu mô phỏng phải là đối tượng JSON")

    multi = _parse_input_func(payload)
    out_idx = int(payload.get("output_index", 0) or 0)
    if not (0 <= out_idx < multi.m):
        raise BadRequestError("Chỉ số đầu ra không hợp lệ")
    f = multi.outputs[out_idx]
    if f.n > 8:
        raise BadRequestError("Mô phỏng dạng sóng hỗ trợ tối đa 8 biến")

    toggle_var = str(payload.get("toggle_var", f.var_names[0]))
    if toggle_var not in f.var_names:
        raise BadRequestError(f"Biến cần đảo {toggle_var!r} không thuộc {list(f.var_names)}")

    raw_vals = payload.get("values", {})
    init_vals: dict[str, int] = {}
    for v in f.var_names:
        if isinstance(raw_vals, Mapping) and v in raw_vals:
            init_vals[v] = 1 if int(raw_vals[v]) else 0
        else:
            init_vals[v] = 1

    mres = minimize_multi(MultiBoolFunc(n=f.n, var_names=f.var_names, outputs=(f,)), form="SOP")
    min_cubes = mres.per_output_cubes[0]
    min_expr = mres.per_output_expressions[0]

    hf = minimize_hazard_free(f, min_cubes)
    sim_min = simulate_transition(f.var_names, min_cubes, init_vals, toggle_var, t_end=5)
    sim_hf = simulate_transition(f.var_names, hf.hazard_free_cubes, init_vals, toggle_var, t_end=5)

    return {
        "ok": True,
        "toggle_var": toggle_var,
        "from_val": sim_min["from_val"],
        "to_val": sim_min["to_val"],
        "minimal": {
            "expression": min_expr,
            "has_glitch": sim_min["has_glitch"],
            "f_init": sim_min["f_init"],
            "f_final": sim_min["f_final"],
            "svg": render_waveform_svg(sim_min, title=min_expr),
        },
        "hazard_free": {
            "expression": hf.hazard_free_expression,
            "has_glitch": sim_hf["has_glitch"],
            "f_init": sim_hf["f_init"],
            "f_final": sim_hf["f_final"],
            "svg": render_waveform_svg(sim_hf, title=hf.hazard_free_expression),
        },
    }


def handle_benchmark(payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Live benchmark comparing Hash-table QM (Alg. 1) vs Naive QM (Alg. 6.1) + T_n check."""
    payload = payload or {}
    max_n = int(payload.get("max_n", 9))
    max_n = max(4, min(10, max_n))
    seed = int(payload.get("seed", 20261216))
    rng = random.Random(seed)

    qm_rows = []
    for n in range(4, max_n + 1):
        # Generate random 50% density Boolean function
        on = 0
        for m in range(1 << n):
            if rng.random() < 0.5:
                on |= 1 << m
        t0 = time.perf_counter()
        pis_fast = prime_implicants(n, on)
        fast_ms = (time.perf_counter() - t0) * 1000.0

        naive_ms: float | None = None
        speedup: float | None = None
        if n <= 9:
            t1 = time.perf_counter()
            pis_naive = prime_implicants_naive(n, on)
            naive_ms = (time.perf_counter() - t1) * 1000.0
            assert len(pis_fast) == len(pis_naive)
            speedup = round(naive_ms / max(fast_ms, 1e-6), 2)

        qm_rows.append(
            {
                "n": n,
                "minterms": on.bit_count(),
                "primes": len(pis_fast),
                "hash_ms": round(fast_ms, 3),
                "naive_ms": round(naive_ms, 3) if naive_ms is not None else None,
                "speedup": speedup,
            }
        )

    # Lower-bound threshold family T_n (Prop. 4.13) for n = 3, 6, 9
    tn_rows = []
    for n in (3, 6, 9):
        on, dc = threshold_family_mask(n)
        t0 = time.perf_counter()
        pis = prime_implicants(n, on, dc)
        ms = (time.perf_counter() - t0) * 1000.0
        k = n // 3
        exact = math.factorial(n) // (math.factorial(k) ** 3)
        ratio = len(pis) / ((3 ** n) / n)
        tn_rows.append(
            {
                "n": n,
                "primes_qm": len(pis),
                "formula": exact,
                "ratio": round(ratio, 4),
                "time_ms": round(ms, 3),
            }
        )

    return {
        "ok": True,
        "seed": seed,
        "qm_comparison": qm_rows,
        "lower_bound_family": tn_rows,
    }


def call(name: str, payload_json: str = "{}") -> str:
    """Unified JSON string entrypoint (used directly by Pyodide in static deployments)."""
    try:
        data = json.loads(payload_json) if payload_json else {}
        if name == "health":
            res = handle_health(data)
        elif name == "synthesize":
            res = handle_synthesize(data)
        elif name == "simulate":
            res = handle_simulate(data)
        elif name == "benchmark":
            res = handle_benchmark(data)
        else:
            return json.dumps({"ok": False, "error": f"Hàm không tồn tại: {name!r}", "status": 400}, ensure_ascii=False)
        return json.dumps(res, ensure_ascii=False)
    except BadRequestError as exc:
        return json.dumps({"ok": False, "error": str(exc), "status": 400}, ensure_ascii=False)
    except Exception as exc:
        return json.dumps({"ok": False, "error": f"Lỗi xử lý dữ liệu: {exc}", "status": 400}, ensure_ascii=False)
