"""Espresso .pla parser and formatter (Section 5.2, MCNC benchmarks)."""

from __future__ import annotations

from typing import Sequence

from .boolfunc import BoolFunc, MAX_VARS, MultiBoolFunc, default_var_names
from .cube import Cube


def parse_pla(text: str) -> MultiBoolFunc:
    """Parse an Espresso PLA specification into a MultiBoolFunc.

    Supports .i, .o, .ilb, .ob, .type (f, fd, fr, fdr), .p, .e and comments (#).
    """
    n_in: int | None = None
    n_out: int | None = None
    in_labels: list[str] | None = None
    out_labels: list[str] | None = None
    pla_type = "fd"
    rows: list[tuple[str, str]] = []

    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("."):
            parts = line.split()
            cmd = parts[0].lower()
            if cmd == ".i":
                if len(parts) < 2 or not parts[1].isdigit():
                    raise ValueError(f"Dòng {line_no}: thiếu số đầu vào sau .i")
                n_in = int(parts[1])
            elif cmd == ".o":
                if len(parts) < 2 or not parts[1].isdigit():
                    raise ValueError(f"Dòng {line_no}: thiếu số đầu ra sau .o")
                n_out = int(parts[1])
            elif cmd == ".ilb":
                in_labels = parts[1:]
            elif cmd == ".ob":
                out_labels = parts[1:]
            elif cmd == ".type":
                if len(parts) >= 2:
                    pla_type = parts[1].lower()
            elif cmd == ".e" or cmd == ".end":
                break
            elif cmd in (".p", ".phase", ".kiss", ".s"):
                continue
            else:
                continue
        else:
            parts = line.split()
            if len(parts) != 2:
                raise ValueError(f"Dòng {line_no}: mỗi dòng PLA cần đúng 2 cột (đầu vào đầu ra)")
            rows.append((parts[0], parts[1]))

    if n_in is None:
        if rows:
            n_in = len(rows[0][0])
        elif in_labels:
            n_in = len(in_labels)
        else:
            raise ValueError("PLA thiếu khai báo .i và không có dữ liệu")
    if n_out is None:
        if rows:
            n_out = len(rows[0][1])
        elif out_labels:
            n_out = len(out_labels)
        else:
            n_out = 1

    if not (1 <= n_in <= MAX_VARS):
        raise ValueError(f"Số đầu vào PLA n={n_in} ngoài phạm vi [1, {MAX_VARS}]")
    if n_out < 1 or n_out > 64:
        raise ValueError(f"Số đầu ra PLA m={n_out} ngoài phạm vi [1, 64]")

    var_names = tuple(in_labels) if (in_labels and len(in_labels) == n_in) else default_var_names(n_in)
    out_names = tuple(out_labels) if (out_labels and len(out_labels) == n_out) else (
        ("f",) if n_out == 1 else tuple(f"f{i}" for i in range(n_out))
    )

    on_masks = [0] * n_out
    dc_masks = [0] * n_out
    off_masks = [0] * n_out

    for idx, (pat, out_pat) in enumerate(rows):
        if len(pat) != n_in:
            raise ValueError(f"Dòng dữ liệu {idx + 1}: độ dài đầu vào {len(pat)} != .i {n_in}")
        if len(out_pat) != n_out:
            raise ValueError(f"Dòng dữ liệu {idx + 1}: độ dài đầu ra {len(out_pat)} != .o {n_out}")
        cube = Cube.from_pattern(pat)
        cmask = cube.cover_mask(n_in)
        for j, ch in enumerate(out_pat):
            if ch == "1":
                on_masks[j] |= cmask
            elif ch in ("-", "x", "X", "~"):
                if ch != "~":
                    dc_masks[j] |= cmask
            elif ch == "0":
                off_masks[j] |= cmask
            else:
                raise ValueError(f"Ký tự đầu ra PLA không hợp lệ: {ch!r}")

    # Resolve ON/DC priority according to .type
    outputs: list[BoolFunc] = []
    full = (1 << (1 << n_in)) - 1
    for j in range(n_out):
        if "d" in pla_type and "r" not in pla_type:
            # ON beats DC when overlapping; DC covers remaining non-ON
            on_j = on_masks[j]
            dc_j = dc_masks[j] & ~on_j
        elif "r" in pla_type and "f" not in pla_type:
            off_j = off_masks[j]
            dc_j = dc_masks[j] & ~off_j
            on_j = full & ~(off_j | dc_j)
        else:
            on_j = on_masks[j]
            dc_j = dc_masks[j] & ~on_j
        outputs.append(
            BoolFunc(n=n_in, on_mask=on_j, dc_mask=dc_j, var_names=var_names, name=out_names[j])
        )
    return MultiBoolFunc(n=n_in, var_names=var_names, outputs=tuple(outputs))


def format_pla(
    func: MultiBoolFunc,
    cubes: Sequence[Cube] | None = None,
    tags: Sequence[int] | None = None,
) -> str:
    """Format a MultiBoolFunc (or minimized shared cubes) as Espresso .pla."""
    lines = [
        f".i {func.n}",
        f".o {func.m}",
        ".ilb " + " ".join(func.var_names),
        ".ob " + " ".join(func.output_names),
    ]
    if cubes is not None and tags is not None:
        lines.append(f".p {len(cubes)}")
        for c, t in zip(cubes, tags):
            out_str = "".join("1" if (t >> j) & 1 else "0" for j in range(func.m))
            lines.append(f"{c.to_pattern(func.n)} {out_str}")
    else:
        rows = []
        for m in range(1 << func.n):
            bit = 1 << m
            outs = []
            has_nonzero = False
            for f in func.outputs:
                if f.on_mask & bit:
                    outs.append("1")
                    has_nonzero = True
                elif f.dc_mask & bit:
                    outs.append("-")
                    has_nonzero = True
                else:
                    outs.append("0")
            if has_nonzero:
                rows.append(f"{m:0{func.n}b} {''.join(outs)}")
        lines.append(f".p {len(rows)}")
        lines.extend(rows)
    lines.append(".e")
    return "\n".join(lines) + "\n"
