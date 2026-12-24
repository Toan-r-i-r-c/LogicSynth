"""LogicSynth — Combinational Logic Synthesizer (Discrete Mathematics, Topic 35).

Pure-Python (standard library only) implementation covering:
- Cube and incomplete/multi-output Boolean function representation (bitmasks)
- LL(1) recursive-descent Boolean expression parser with bit-parallel evaluation
- Hash-table Quine-McCluskey (Algorithm 1) & naive comparison (Algorithm 6.1)
- Weighted set cover: reduction rules, Petrick's method, Branch & Bound with
  independent-set / dual LP / Lagrangian lower bounds, Chvátal greedy
- Single-output SOP/POS and multi-output shared prime implicant minimization
- Technology mapping (AON, NAND, NOR), fan-in splitting, structural hashing,
  cost & depth calculation, bit-parallel exhaustive verification
- Karnaugh map SVG (up to 6 vars), ANSI/IEEE gate schematic SVG, Verilog + testbench
- Static-1 hazard detection, hazard-free SOP synthesis, unit-delay waveform SVG
- Espresso .pla parser/writer and CLI
"""

from .cube import Cube
from .boolfunc import BoolFunc, MultiBoolFunc, var_mask
from .parser import ParseError, parse_expression, parse_multi_expression, eval_ast_bits
from .qm import prime_implicants, prime_implicants_naive, qm_steps
from .cover import CoverResult, solve_cover, greedy_cover, petrick_all_min, branch_and_bound
from .minimize import (
    MinimizeResult,
    MultiMinimizeResult,
    minimize_sop,
    minimize_pos,
    minimize_multi,
    multi_output_primes,
)
from .netlist import (
    Gate,
    Netlist,
    DEFAULT_COSTS,
    build_sop_netlist,
    build_pos_netlist,
    build_multi_netlist,
    map_netlist,
    simulate_netlist_bits,
    simulate_transition,
    netlist_stats,
)
from .verify import verify_function, verify_netlist
from .verilog import to_verilog, to_testbench
from .kmap import render_kmap_svg
from .schematic import render_schematic_svg
from .hazard import detect_static1_hazards, minimize_hazard_free
from .waveform import render_waveform_svg
from .pla import parse_pla, format_pla

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "Cube",
    "BoolFunc",
    "MultiBoolFunc",
    "var_mask",
    "ParseError",
    "parse_expression",
    "parse_multi_expression",
    "eval_ast_bits",
    "prime_implicants",
    "prime_implicants_naive",
    "qm_steps",
    "CoverResult",
    "solve_cover",
    "greedy_cover",
    "petrick_all_min",
    "branch_and_bound",
    "MinimizeResult",
    "MultiMinimizeResult",
    "minimize_sop",
    "minimize_pos",
    "minimize_multi",
    "multi_output_primes",
    "Gate",
    "Netlist",
    "DEFAULT_COSTS",
    "build_sop_netlist",
    "build_pos_netlist",
    "build_multi_netlist",
    "map_netlist",
    "simulate_netlist_bits",
    "simulate_transition",
    "netlist_stats",
    "verify_function",
    "verify_netlist",
    "to_verilog",
    "to_testbench",
    "render_kmap_svg",
    "render_schematic_svg",
    "detect_static1_hazards",
    "minimize_hazard_free",
    "render_waveform_svg",
    "parse_pla",
    "format_pla",
]
