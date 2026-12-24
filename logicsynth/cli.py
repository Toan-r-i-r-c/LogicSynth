"""Command-line interface for LogicSynth (Appendix A.2)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .boolfunc import BoolFunc, MultiBoolFunc, default_var_names, parse_index_list
from .minimize import minimize_multi
from .netlist import build_multi_netlist, map_netlist, netlist_stats
from .parser import parse_multi_expression
from .pla import parse_pla
from .verify import verify_netlist
from .verilog import to_testbench, to_verilog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="logicsynth",
        description="LogicSynth — Trình tổng hợp mạch logic tổ hợp (Đề tài 35)",
    )
    parser.add_argument("-n", type=int, help="Số biến (1..16)")
    parser.add_argument("-m", type=str, default="", help="Danh sách minterm (vd: 0,1,4-7,13-15)")
    parser.add_argument("-d", type=str, default="", help="Danh sách don't-care (vd: 10-15)")
    parser.add_argument("-e", "--expr", type=str, help="Biểu thức logic (nhiều đầu ra cách nhau bởi ';')")
    parser.add_argument("--pla", type=str, help="Đường dẫn tệp .pla")
    parser.add_argument("--single-letter", action="store_true", help="Chế độ biến một chữ cái")
    parser.add_argument("--form", choices=["SOP", "POS", "sop", "pos"], default="SOP")
    parser.add_argument("--method", choices=["auto", "petrick", "bnb", "greedy"], default="auto")
    parser.add_argument("--library", choices=["aon", "nand", "nor", "AON", "NAND", "NOR"], default="nand")
    parser.add_argument("--max-fanin", type=int, default=None)
    parser.add_argument("--verilog", type=str, default=None, help="Xuất Verilog ra tệp")
    parser.add_argument("--testbench", type=str, default=None, help="Xuất testbench ra tệp")

    args = parser.parse_args(argv)
    form = args.form.upper()
    lib = args.library.upper()

    try:
        if args.pla:
            multi = parse_pla(Path(args.pla).read_text(encoding="utf-8"))
        elif args.expr:
            multi = parse_multi_expression(args.expr, single_letter=args.single_letter)
        elif args.n is not None:
            mts = parse_index_list(args.m, args.n)
            dcs = parse_index_list(args.d, args.n)
            bf = BoolFunc.from_minterms(args.n, mts, dcs, var_names=default_var_names(args.n))
            multi = MultiBoolFunc(n=bf.n, var_names=bf.var_names, outputs=(bf,))
        else:
            parser.print_help()
            return 1
    except Exception as exc:
        print(f"Lỗi dữ liệu vào: {exc}", file=sys.stderr)
        return 2

    res = minimize_multi(multi, form=form, method=args.method)
    for f, expr, pr in zip(multi.outputs, res.per_output_expressions, res.per_output_results):
        cert = "tối ưu (đã chứng nhận)" if pr.cover.optimal else f"nghiệm khả thi (gap {pr.cover.gap_ratio * 100:.1f}%)"
        print(f"{f.name} = {expr}    [{pr.literals} từ tố, {cert}, {pr.cover.method}]")

    out_map = {f.name: cubes for f, cubes in zip(multi.outputs, res.per_output_cubes)}
    aon = build_multi_netlist(multi.var_names, out_map, form=form)
    mapped = map_netlist(aon, library=lib, max_fanin=args.max_fanin)
    stats = netlist_stats(mapped)
    ver = verify_netlist(multi, mapped)
    ver_str = "ĐÚNG" if ver["verified"] else f"SAI ({ver['counterexample']})"
    print(
        f"Mạch ({lib.lower()}): {stats['gates']} cổng, {stats['inputs']} đầu vào, "
        f"độ sâu {stats['depth']}, chi phí {stats['cost']}; "
        f"kiểm chứng vét cạn ({ver['checked_points']} điểm): {ver_str}"
    )

    if args.verilog:
        Path(args.verilog).write_text(to_verilog(mapped), encoding="utf-8")
        print(f"Đã ghi Verilog: {args.verilog}")
    if args.testbench:
        Path(args.testbench).write_text(to_testbench(multi), encoding="utf-8")
        print(f"Đã ghi testbench: {args.testbench}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
