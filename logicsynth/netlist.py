"""DAG netlist, technology mapping (AON/NAND/NOR), simulation & cost model (Section 4.5).

Cost model: c(t) = (alpha_t, beta_t), gate cost = alpha_t + beta_t * fanin.
Default costs approximate CMOS transistor counts:
- NOT (1 input): 2 transistors
- NAND / NOR (q inputs): 2q transistors
- AND / OR (q inputs): 2q + 2 transistors
- XOR / XNOR (2 inputs): 10 transistors
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

from .boolfunc import var_mask
from .cube import Cube

# (alpha_t, beta_t) where cost(gate) = alpha_t + beta_t * fanin
DEFAULT_COSTS: dict[str, tuple[float, float]] = {
    "NOT": (0.0, 2.0),
    "NAND": (0.0, 2.0),
    "NOR": (0.0, 2.0),
    "AND": (2.0, 2.0),
    "OR": (2.0, 2.0),
    "BUF": (0.0, 0.0),
}


@dataclass(frozen=True)
class Gate:
    """Single logic gate in a DAG netlist."""

    name: str
    kind: str  # 'NOT', 'AND', 'OR', 'NAND', 'NOR', 'CONST0', 'CONST1', 'BUF'
    inputs: tuple[str, ...]  # signal names (primary inputs or earlier gate names)


@dataclass
class Netlist:
    """Combinational logic DAG in topological order."""

    inputs: tuple[str, ...]
    outputs: dict[str, str]  # output_name -> signal_name
    gates: list[Gate] = field(default_factory=list)
    library: str = "AON"

    def copy(self) -> "Netlist":
        return Netlist(
            inputs=self.inputs,
            outputs=dict(self.outputs),
            gates=list(self.gates),
            library=self.library,
        )


def _norm_inputs(kind: str, inputs: Sequence[str]) -> tuple[str, ...]:
    if kind in ("CONST0", "CONST1"):
        return ()
    if kind in ("NOT", "BUF"):
        return (inputs[0],)
    # Commutative gates: deduplicate exact duplicates if NOT NAND/NOR single-input inversion
    if kind in ("AND", "OR", "NAND", "NOR"):
        seen: list[str] = []
        for s in inputs:
            if s not in seen:
                seen.append(s)
        if len(seen) == 0:
            return tuple(inputs)
        return tuple(seen)
    return tuple(inputs)


class _NetBuilder:
    """Incremental netlist builder with double-inversion elimination and structural hashing."""

    def __init__(self, inputs: Sequence[str], *, hash_gates: bool = True) -> None:
        self.inputs = tuple(inputs)
        self.gates: list[Gate] = []
        self._by_name: dict[str, Gate] = {}
        self._inv_of: dict[str, str] = {}
        self._hash: dict[tuple[str, tuple[str, ...]], str] = {}
        self._counter = 0
        self._hash_gates = hash_gates

    def _new_name(self, prefix: str = "g") -> str:
        self._counter += 1
        return f"{prefix}{self._counter}"

    def add_gate(self, kind: str, inputs: Sequence[str]) -> str:
        norm = _norm_inputs(kind, inputs)
        # Constant folding trivial cases
        if kind in ("CONST0", "CONST1"):
            key = (kind, ())
            if self._hash_gates and key in self._hash:
                return self._hash[key]
            name = self._new_name("c")
            g = Gate(name, kind, ())
            self.gates.append(g)
            self._by_name[name] = g
            self._hash[key] = name
            return name

        # Double-inversion cancellation for NOT(NOT(x)) and NAND(x,x)/NOR(x,x)
        if kind == "NOT":
            sig = norm[0]
            if sig in self._by_name and self._by_name[sig].kind == "NOT":
                return self._by_name[sig].inputs[0]
        if kind == "NAND" and len(norm) == 1:
            sig = norm[0]
            if sig in self._by_name:
                pg = self._by_name[sig]
                if pg.kind == "NAND" and len(pg.inputs) == 1:
                    return pg.inputs[0]
        if kind == "NOR" and len(norm) == 1:
            sig = norm[0]
            if sig in self._by_name:
                pg = self._by_name[sig]
                if pg.kind == "NOR" and len(pg.inputs) == 1:
                    return pg.inputs[0]

        if kind in ("AND", "OR") and len(norm) == 1:
            return norm[0]

        key = (kind, tuple(sorted(norm)) if kind in ("AND", "OR", "NAND", "NOR") else norm)
        if self._hash_gates and key in self._hash:
            return self._hash[key]

        name = self._new_name("g")
        g = Gate(name, kind, norm)
        self.gates.append(g)
        self._by_name[name] = g
        self._hash[key] = name
        return name


def build_sop_netlist(
    var_names: Sequence[str],
    cubes: Sequence[Cube],
    out_name: str = "f",
) -> Netlist:
    """Build a canonical two-level AON netlist from SOP cubes."""
    return build_multi_netlist(var_names, {out_name: cubes}, form="SOP")


def build_pos_netlist(
    var_names: Sequence[str],
    cubes: Sequence[Cube],
    out_name: str = "f",
) -> Netlist:
    """Build a canonical two-level AON netlist from POS cubes (of f_bar)."""
    return build_multi_netlist(var_names, {out_name: cubes}, form="POS")


def build_multi_netlist(
    var_names: Sequence[str],
    output_cubes: Mapping[str, Sequence[Cube]],
    *,
    form: str = "SOP",
) -> Netlist:
    """Build a shared two-level AON netlist for one or more outputs."""
    n = len(var_names)
    b = _NetBuilder(var_names)
    outputs: dict[str, str] = {}

    def get_lit(idx: int, positive: bool) -> str:
        name = var_names[idx]
        return name if positive else b.add_gate("NOT", [name])

    for out_name, cubes in output_cubes.items():
        if form.upper() == "SOP":
            if not cubes:
                outputs[out_name] = b.add_gate("CONST0", [])
                continue
            if any(c.literals() == 0 for c in cubes):
                outputs[out_name] = b.add_gate("CONST1", [])
                continue
            term_sigs: list[str] = []
            for c in cubes:
                lits: list[str] = []
                for i in range(n):
                    bit = 1 << (n - 1 - i)
                    if c.care & bit:
                        lits.append(get_lit(i, bool(c.value & bit)))
                term_sigs.append(lits[0] if len(lits) == 1 else b.add_gate("AND", lits))
            outputs[out_name] = term_sigs[0] if len(term_sigs) == 1 else b.add_gate("OR", term_sigs)
        else:
            # POS: cubes come from f_bar, each cube becomes an OR clause of negated literals
            if not cubes:
                outputs[out_name] = b.add_gate("CONST1", [])
                continue
            if any(c.literals() == 0 for c in cubes):
                outputs[out_name] = b.add_gate("CONST0", [])
                continue
            clause_sigs: list[str] = []
            for c in cubes:
                lits = []
                for i in range(n):
                    bit = 1 << (n - 1 - i)
                    if c.care & bit:
                        # De Morgan: bit=1 -> complemented literal
                        lits.append(get_lit(i, not bool(c.value & bit)))
                clause_sigs.append(lits[0] if len(lits) == 1 else b.add_gate("OR", lits))
            outputs[out_name] = (
                clause_sigs[0] if len(clause_sigs) == 1 else b.add_gate("AND", clause_sigs)
            )

    return Netlist(inputs=tuple(var_names), outputs=outputs, gates=b.gates, library="AON")


def _split_fanin(
    b: _NetBuilder,
    kind: str,
    sigs: Sequence[str],
    max_fanin: int | None,
) -> str:
    """Split an associative gate (AND/OR) into a balanced tree obeying max_fanin."""
    items = list(sigs)
    if max_fanin is None or max_fanin < 2 or len(items) <= max_fanin:
        return b.add_gate(kind, items)
    while len(items) > max_fanin:
        next_layer: list[str] = []
        for i in range(0, len(items), max_fanin):
            chunk = items[i : i + max_fanin]
            next_layer.append(chunk[0] if len(chunk) == 1 else b.add_gate(kind, chunk))
        items = next_layer
    return items[0] if len(items) == 1 else b.add_gate(kind, items)


def _remove_dead_gates(net: Netlist) -> Netlist:
    """Drop gates that cannot reach any primary output."""
    gate_map = {g.name: g for g in net.gates}
    live: set[str] = set()
    stack = list(net.outputs.values())
    while stack:
        s = stack.pop()
        if s in gate_map and s not in live:
            live.add(s)
            stack.extend(gate_map[s].inputs)
    return Netlist(
        inputs=net.inputs,
        outputs=dict(net.outputs),
        gates=[g for g in net.gates if g.name in live],
        library=net.library,
    )


def map_netlist(
    net: Netlist,
    library: str = "AON",
    *,
    max_fanin: int | None = None,
) -> Netlist:
    """Technology-map an AON netlist to AON, NAND-only, or NOR-only (Theorem 4.11).

    Applies balanced fan-in splitting, De Morgan rewriting, double-inverter
    cancellation, structural hashing, and dead-gate elimination.
    """
    lib = library.upper().strip()
    if lib not in ("AON", "NAND", "NOR"):
        raise ValueError(f"Thư viện cổng không hỗ trợ: {library!r} (chỉ AON, NAND, NOR)")

    b = _NetBuilder(net.inputs)
    sig_map: dict[str, str] = {inp: inp for inp in net.inputs}

    def inv_nand(s: str) -> str:
        return b.add_gate("NAND", [s])

    def inv_nor(s: str) -> str:
        return b.add_gate("NOR", [s])

    for g in net.gates:
        ins = [sig_map[x] for x in g.inputs]
        if lib == "AON":
            if g.kind in ("CONST0", "CONST1", "NOT", "BUF"):
                sig_map[g.name] = b.add_gate(g.kind, ins)
            else:
                sig_map[g.name] = _split_fanin(b, g.kind, ins, max_fanin)
        elif lib == "NAND":
            if g.kind in ("CONST0", "CONST1"):
                sig_map[g.name] = b.add_gate(g.kind, [])
            elif g.kind == "BUF":
                sig_map[g.name] = ins[0]
            elif g.kind == "NOT":
                sig_map[g.name] = inv_nand(ins[0])
            elif g.kind == "AND":
                if max_fanin is None or max_fanin < 2 or len(ins) <= max_fanin:
                    sig_map[g.name] = inv_nand(b.add_gate("NAND", ins))
                else:
                    # Tree of NAND + inverter (collapsed by _NetBuilder where adjacent)
                    items = ins
                    while len(items) > max_fanin:
                        nxt = []
                        for i in range(0, len(items), max_fanin):
                            ch = items[i : i + max_fanin]
                            nxt.append(ch[0] if len(ch) == 1 else inv_nand(b.add_gate("NAND", ch)))
                        items = nxt
                    sig_map[g.name] = items[0] if len(items) == 1 else inv_nand(b.add_gate("NAND", items))
            elif g.kind == "OR":
                # OR(a_i) = NAND(NOT(a_i)) — double inversions cancel with AND outputs!
                if max_fanin is None or max_fanin < 2 or len(ins) <= max_fanin:
                    sig_map[g.name] = b.add_gate("NAND", [inv_nand(x) for x in ins])
                else:
                    items = ins
                    while len(items) > max_fanin:
                        nxt = []
                        for i in range(0, len(items), max_fanin):
                            ch = items[i : i + max_fanin]
                            nxt.append(ch[0] if len(ch) == 1 else b.add_gate("NAND", [inv_nand(x) for x in ch]))
                        items = nxt
                    sig_map[g.name] = (
                        items[0] if len(items) == 1 else b.add_gate("NAND", [inv_nand(x) for x in items])
                    )
            else:
                sig_map[g.name] = b.add_gate(g.kind, ins)
        else:
            # NOR-only dual transformation
            if g.kind in ("CONST0", "CONST1"):
                sig_map[g.name] = b.add_gate(g.kind, [])
            elif g.kind == "BUF":
                sig_map[g.name] = ins[0]
            elif g.kind == "NOT":
                sig_map[g.name] = inv_nor(ins[0])
            elif g.kind == "OR":
                if max_fanin is None or max_fanin < 2 or len(ins) <= max_fanin:
                    sig_map[g.name] = inv_nor(b.add_gate("NOR", ins))
                else:
                    items = ins
                    while len(items) > max_fanin:
                        nxt = []
                        for i in range(0, len(items), max_fanin):
                            ch = items[i : i + max_fanin]
                            nxt.append(ch[0] if len(ch) == 1 else inv_nor(b.add_gate("NOR", ch)))
                        items = nxt
                    sig_map[g.name] = items[0] if len(items) == 1 else inv_nor(b.add_gate("NOR", items))
            elif g.kind == "AND":
                if max_fanin is None or max_fanin < 2 or len(ins) <= max_fanin:
                    sig_map[g.name] = b.add_gate("NOR", [inv_nor(x) for x in ins])
                else:
                    items = ins
                    while len(items) > max_fanin:
                        nxt = []
                        for i in range(0, len(items), max_fanin):
                            ch = items[i : i + max_fanin]
                            nxt.append(ch[0] if len(ch) == 1 else b.add_gate("NOR", [inv_nor(x) for x in ch]))
                        items = nxt
                    sig_map[g.name] = (
                        items[0] if len(items) == 1 else b.add_gate("NOR", [inv_nor(x) for x in items])
                    )
            else:
                sig_map[g.name] = b.add_gate(g.kind, ins)

    mapped = Netlist(
        inputs=net.inputs,
        outputs={k: sig_map[v] for k, v in net.outputs.items()},
        gates=b.gates,
        library=lib,
    )
    return _remove_dead_gates(mapped)


def simulate_netlist_bits(net: Netlist) -> dict[str, int]:
    """Bit-parallel simulation of every output across all 2^n combinations (Prop. 4.12)."""
    n = len(net.inputs)
    full = (1 << (1 << n)) - 1
    vals: dict[str, int] = {name: var_mask(n, i) for i, name in enumerate(net.inputs)}
    for g in net.gates:
        if g.kind == "CONST0":
            vals[g.name] = 0
        elif g.kind == "CONST1":
            vals[g.name] = full
        elif g.kind == "BUF":
            vals[g.name] = vals[g.inputs[0]]
        elif g.kind == "NOT":
            vals[g.name] = full ^ vals[g.inputs[0]]
        elif g.kind == "AND":
            acc = full
            for inp in g.inputs:
                acc &= vals[inp]
            vals[g.name] = acc
        elif g.kind == "OR":
            acc = 0
            for inp in g.inputs:
                acc |= vals[inp]
            vals[g.name] = acc
        elif g.kind == "NAND":
            if len(g.inputs) == 1:
                vals[g.name] = full ^ vals[g.inputs[0]]
            else:
                acc = full
                for inp in g.inputs:
                    acc &= vals[inp]
                vals[g.name] = full ^ acc
        elif g.kind == "NOR":
            if len(g.inputs) == 1:
                vals[g.name] = full ^ vals[g.inputs[0]]
            else:
                acc = 0
                for inp in g.inputs:
                    acc |= vals[inp]
                vals[g.name] = full ^ acc
        else:
            raise ValueError(f"Loại cổng không hỗ trợ: {g.kind!r}")
    return {out: vals[sig] for out, sig in net.outputs.items()}


def netlist_stats(
    net: Netlist,
    costs: Mapping[str, tuple[float, float]] | None = None,
) -> dict[str, object]:
    """Compute gate count, total fan-in, logic depth, CMOS cost, and breakdown."""
    cost_tbl = dict(DEFAULT_COSTS)
    if costs:
        cost_tbl.update(costs)

    depths: dict[str, int] = {inp: 0 for inp in net.inputs}
    total_inputs = 0
    total_cost = 0.0
    breakdown: dict[str, int] = {}

    for g in net.gates:
        if g.kind in ("CONST0", "CONST1", "BUF"):
            depths[g.name] = 0 if g.kind != "BUF" else depths[g.inputs[0]]
            breakdown[g.kind] = breakdown.get(g.kind, 0) + 1
            continue
        fanin = len(g.inputs)
        # Visual 1-input NAND/NOR inverter still uses 2 transistors (2*1)
        total_inputs += fanin
        alpha, beta = cost_tbl.get(g.kind, (0.0, 2.0))
        total_cost += alpha + beta * fanin
        d = max((depths[s] for s in g.inputs), default=0) + 1
        depths[g.name] = d
        label = f"{g.kind}{fanin}" if g.kind in ("NAND", "NOR") and fanin == 1 else g.kind
        breakdown[label] = breakdown.get(label, 0) + 1

    max_depth = max((depths.get(sig, 0) for sig in net.outputs.values()), default=0)
    gate_count = len([g for g in net.gates if g.kind not in ("CONST0", "CONST1", "BUF")])
    return {
        "gates": gate_count,
        "inputs": total_inputs,
        "depth": max_depth,
        "cost": round(total_cost, 2),
        "breakdown": breakdown,
    }


def _eval_gate_scalar(kind: str, inputs: Sequence[str], state: Mapping[str, int]) -> int:
    if kind == "CONST0":
        return 0
    if kind == "CONST1":
        return 1
    if kind == "BUF":
        return state[inputs[0]]
    if kind == "NOT":
        return 1 - state[inputs[0]]
    if kind == "AND":
        return 1 if all(state[i] for i in inputs) else 0
    if kind == "OR":
        return 1 if any(state[i] for i in inputs) else 0
    if kind == "NAND":
        return 0 if all(state[i] for i in inputs) else 1
    if kind == "NOR":
        return 0 if any(state[i] for i in inputs) else 1
    return 0


def simulate_transition(
    var_names: Sequence[str],
    cubes: Sequence[Cube],
    init_values: Mapping[str, int],
    toggle_var: str,
    *,
    t_end: int = 5,
) -> dict[str, object]:
    """Event-driven unit-delay simulation of a single-input transition on a 2-level SOP.

    Every gate (NOT, AND, OR) has delay = 1 unit, matching Figure 6.4 of the report:
    when x toggles 1 -> 0 with y = z = 1 in x'z + xy, xy falls at t=1 while x'z rises
    at t=2 (after inverter x'), causing a static-1 glitch on f during [2, 3)!
    """
    if toggle_var not in var_names:
        raise ValueError(f"Biến đảo {toggle_var!r} không thuộc {list(var_names)}")
    n = len(var_names)
    idx_map = {v: i for i, v in enumerate(var_names)}

    # Build explicit nodes with unit delay
    init_in = {v: (1 if init_values.get(v, 0) else 0) for v in var_names}
    next_in = dict(init_in)
    next_in[toggle_var] = 1 - init_in[toggle_var]

    # Precompute steady-state values at t = 0-
    state: dict[str, int] = dict(init_in)
    for v in var_names:
        state[f"{v}'"] = 1 - init_in[v]
    term_labels: list[str] = []
    term_defs: list[tuple[str, list[str]]] = []
    for c in cubes:
        lbl = c.to_expr(var_names)
        if lbl in [d[0] for d in term_defs]:
            continue
        deps: list[str] = []
        for i in range(n):
            bit = 1 << (n - 1 - i)
            if c.care & bit:
                deps.append(var_names[i] if (c.value & bit) else f"{var_names[i]}'")
        val = 1 if (not deps or all(state[d] for d in deps)) else 0
        state[f"T:{lbl}"] = val
        term_labels.append(lbl)
        term_defs.append((lbl, deps))
    f_init = 1 if any(state[f"T:{lbl}"] for lbl in term_labels) else 0
    state["f"] = f_init

    # Record waveforms: list of (t, value) transitions
    events: dict[str, list[tuple[int, int]]] = {
        toggle_var: [(0, init_in[toggle_var]), (0, next_in[toggle_var])]
    }
    for lbl in term_labels:
        events[lbl] = [(0, state[f"T:{lbl}"])]
    events["f"] = [(0, f_init)]

    # Discrete-time unit-delay evolution
    history: list[dict[str, int]] = [dict(state)]
    cur = dict(state)
    cur[toggle_var] = next_in[toggle_var]
    history[0][toggle_var] = init_in[toggle_var]

    for t in range(1, t_end + 1):
        nxt = dict(cur)
        # Update inverters with delay 1
        for v in var_names:
            val = 1 - cur[v]
            nxt[f"{v}'"] = val
        # Update AND terms with delay 1
        for lbl, deps in term_defs:
            val = 1 if (not deps or all(cur[d] for d in deps)) else 0
            nxt[f"T:{lbl}"] = val
            if val != cur[f"T:{lbl}"]:
                events[lbl].append((t, val))
        # Update OR output with delay 1
        f_val = 1 if any(cur[f"T:{lbl}"] for lbl in term_labels) else 0
        nxt["f"] = f_val
        if f_val != cur["f"]:
            events["f"].append((t, f_val))
        cur = nxt

    # Build step timeline values for t = 0..t_end
    f_vals_after = [v for _, v in events["f"]]
    # Compute steady final f
    f_final = f_vals_after[-1]
    has_glitch = False
    if f_init == 1 and f_final == 1 and any(v == 0 for v in f_vals_after):
        has_glitch = True
    elif f_init == 0 and f_final == 0 and any(v == 1 for v in f_vals_after):
        has_glitch = True

    return {
        "toggle_var": toggle_var,
        "from_val": init_in[toggle_var],
        "to_val": next_in[toggle_var],
        "t_end": t_end,
        "term_labels": term_labels,
        "events": events,
        "f_init": f_init,
        "f_final": f_final,
        "has_glitch": has_glitch,
        "init_vector": init_in,
        "next_vector": next_in,
    }
