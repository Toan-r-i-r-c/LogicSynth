"""Karnaugh map SVG generator up to 6 variables with Gray code & wrap-around loops."""

from __future__ import annotations

import html
from typing import Sequence

from .boolfunc import BoolFunc
from .cube import Cube

# High-contrast, colorblind-friendly palette matching Figure 3.1 style
_GROUP_COLORS = (
    "#2563EB",  # cobalt
    "#DC2626",  # crimson
    "#059669",  # emerald
    "#D97706",  # amber
    "#0891B2",  # teal
    "#BE185D",  # rose
    "#4F46E5",  # indigo
    "#65A30D",  # lime
)

_GRAY_1 = (0, 1)
_GRAY_2 = (0, 1, 3, 2)


def _gray_labels(bits: int) -> tuple[tuple[int, str], ...]:
    seq = _GRAY_1 if bits == 1 else _GRAY_2
    return tuple((v, f"{v:0{bits}b}") for v in seq)


def _find_contiguous_runs(flags: list[bool]) -> list[tuple[int, int, bool, bool]]:
    """Find contiguous True runs on a cyclic axis.

    Returns list of (start, length, open_left, open_right).
    """
    length = len(flags)
    if all(flags):
        return [(0, length, False, False)]
    if not any(flags):
        return []
    runs: list[tuple[int, int, bool, bool]] = []
    # Check wrap-around: flags[0] and flags[-1] both True
    if length == 4 and flags[0] and flags[3] and not (flags[1] and flags[2]):
        # Separate wrapped segments so visually they look open toward the edges
        if flags[1]:
            runs.append((0, 2, True, False))
            runs.append((3, 1, False, True))
        elif flags[2]:
            runs.append((0, 1, True, False))
            runs.append((2, 2, False, True))
        else:
            runs.append((0, 1, True, False))
            runs.append((3, 1, False, True))
        return runs

    i = 0
    while i < length:
        if flags[i]:
            start = i
            while i < length and flags[i]:
                i += 1
            runs.append((start, i - start, False, False))
        else:
            i += 1
    return runs


def _loop_path(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    open_l: bool,
    open_r: bool,
    open_t: bool,
    open_b: bool,
    r: float = 10.0,
) -> str:
    """Draw a rounded rectangle with optional open edges for wrap-around K-map loops."""
    if not (open_l or open_r or open_t or open_b):
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r:.1f}" ry="{r:.1f}"'
    # Build polyline/path leaving wrapped edge open
    segs: list[str] = []
    x1, y1, x2, y2 = x, y, x + w, y + h
    rt = r if not open_t else 0
    # Top edge
    if not open_t:
        segs.append(f"M {x1 + (0 if open_l else r):.1f} {y1:.1f} L {x2 - (0 if open_r else r):.1f} {y1:.1f}")
    # Top-right corner
    if not open_t and not open_r:
        segs.append(f"Q {x2:.1f} {y1:.1f} {x2:.1f} {y1 + r:.1f}")
    # Right edge
    if not open_r:
        segs.append(f"M {x2:.1f} {y1 + (0 if open_t else r):.1f} L {x2:.1f} {y2 - (0 if open_b else r):.1f}")
    # Bottom-right corner
    if not open_b and not open_r:
        segs.append(f"Q {x2:.1f} {y2:.1f} {x2 - r:.1f} {y2:.1f}")
    # Bottom edge
    if not open_b:
        segs.append(f"M {x2 - (0 if open_r else r):.1f} {y2:.1f} L {x1 + (0 if open_l else r):.1f} {y2:.1f}")
    # Bottom-left corner
    if not open_b and not open_l:
        segs.append(f"Q {x1:.1f} {y2:.1f} {x1:.1f} {y2 - r:.1f}")
    # Left edge
    if not open_l:
        segs.append(f"M {x1:.1f} {y2 - (0 if open_b else r):.1f} L {x1:.1f} {y1 + (0 if open_t else r):.1f}")
    # Top-left corner
    if not open_t and not open_l:
        segs.append(f"Q {x1:.1f} {y1:.1f} {x1 + r:.1f} {y1:.1f}")
    return f'<path d="{" ".join(segs)}"'


def render_kmap_svg(
    func: BoolFunc,
    cubes: Sequence[Cube],
    *,
    form: str = "SOP",
) -> str | None:
    """Render a crisp Karnaugh map SVG for 1..6 variables (returns None for n > 6)."""
    n = func.n
    if n > 6:
        return None

    cell = 54 if n <= 4 else 42
    # Determine sub-map layout: 0/1/2 extra MSB variables for 5/6-variable maps
    extra_bits = max(0, n - 4)
    local_n = n - extra_bits
    if local_n == 1:
        row_bits, col_bits = 0, 1
    elif local_n == 2:
        row_bits, col_bits = 1, 1
    elif local_n == 3:
        row_bits, col_bits = 1, 2
    else:
        row_bits, col_bits = 2, 2

    rows = _gray_labels(row_bits) if row_bits > 0 else ((0, ""),)
    cols = _gray_labels(col_bits)
    n_rows = len(rows)
    n_cols = len(cols)

    # Extra-variable grids (5 vars: 1x2, 6 vars: 2x2 in Gray order)
    if extra_bits == 0:
        panels = [(0, 0, 0, "")]
        panel_cols, panel_rows = 1, 1
    elif extra_bits == 1:
        panels = [(0, 0, 0, f"{func.var_names[0]}=0"), (1, 0, 1, f"{func.var_names[0]}=1")]
        panel_cols, panel_rows = 2, 1
    else:
        g_vals = ((0, 0, 0), (0, 1, 1), (1, 0, 3), (1, 1, 2))
        panels = [
            (r, c, v, f"{func.var_names[0]}{func.var_names[1]}={v:02b}")
            for r, c, v in g_vals
        ]
        panel_cols, panel_rows = 2, 2

    row_var_label = "".join(func.var_names[extra_bits : extra_bits + row_bits])
    col_var_label = "".join(func.var_names[extra_bits + row_bits :])
    axis_label = f"{row_var_label}\\{col_var_label}" if row_var_label else col_var_label

    left_pad = 64
    top_pad = 46 + (22 if extra_bits else 0)
    panel_gap_x = 34
    panel_gap_y = 42
    grid_w = n_cols * cell
    grid_h = n_rows * cell

    total_w = left_pad + panel_cols * grid_w + (panel_cols - 1) * panel_gap_x + 28
    # Legend layout
    legend_items = []
    for idx, c in enumerate(cubes):
        color = _GROUP_COLORS[idx % len(_GROUP_COLORS)]
        label = (
            c.to_expr(func.var_names)
            if form.upper() == "SOP"
            else c.to_pos_clause(func.var_names)
        )
        legend_items.append((idx, color, label, c.to_pattern(n)))

    leg_cols = max(1, min(4, int((total_w - 20) // 130)))
    leg_rows = (len(legend_items) + leg_cols - 1) // leg_cols if legend_items else 0
    leg_h = leg_rows * 24 + (14 if leg_rows else 0)
    total_h = top_pad + panel_rows * grid_h + (panel_rows - 1) * panel_gap_y + 20 + leg_h

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w:.0f} {total_h:.0f}" '
        f'width="100%" class="kmap-svg" role="img" aria-label="Bìa Karnaugh {n} biến">',
        "<defs><style>",
        '.km-axis{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#334155;font-weight:600}',
        '.km-hdr{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#475569}',
        '.km-sub{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#0F172A;font-weight:700}',
        '.km-idx{font-family:"JetBrains Mono",monospace;font-size:9px;fill:#94A3B8}',
        '.km-val1{font-family:"JetBrains Mono",monospace;font-size:17px;fill:#0F172A;font-weight:700}',
        '.km-val0{font-family:"JetBrains Mono",monospace;font-size:15px;fill:#CBD5E1;font-weight:500}',
        '.km-valx{font-family:"JetBrains Mono",monospace;font-size:16px;fill:#B45309;font-weight:700}',
        '.km-leg{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#1E293B;font-weight:600}',
        ".km-loop{transition:opacity .18s ease, stroke-width .18s ease;cursor:pointer}",
        ".km-leg-item{cursor:pointer}",
        "</style></defs>",
    ]

    for pr, pc, extra_val, sub_title in panels:
        ox = left_pad + pc * (grid_w + panel_gap_x)
        oy = top_pad + pr * (grid_h + panel_gap_y)

        if sub_title:
            svg.append(
                f'<text x="{ox + grid_w / 2:.1f}" y="{oy - 28:.1f}" text-anchor="middle" class="km-sub">'
                f"{html.escape(sub_title)}</text>"
            )

        # Axis label
        svg.append(
            f'<text x="{ox - 10:.1f}" y="{oy - 12:.1f}" text-anchor="end" class="km-axis">'
            f"{html.escape(axis_label)}</text>"
        )
        # Column headers
        for ci, (_, clbl) in enumerate(cols):
            svg.append(
                f'<text x="{ox + ci * cell + cell / 2:.1f}" y="{oy - 10:.1f}" text-anchor="middle" class="km-hdr">'
                f"{clbl}</text>"
            )
        # Row headers
        if row_bits > 0:
            for ri, (_, rlbl) in enumerate(rows):
                svg.append(
                    f'<text x="{ox - 12:.1f}" y="{oy + ri * cell + cell / 2 + 4:.1f}" text-anchor="end" class="km-hdr">'
                    f"{rlbl}</text>"
                )

        # Cells background & text
        for ri, (rval, _) in enumerate(rows):
            for ci, (cval, _) in enumerate(cols):
                local_m = (rval << col_bits) | cval
                m = (extra_val << local_n) | local_m
                cx = ox + ci * cell
                cy = oy + ri * cell
                bit = 1 << m
                if func.on_mask & bit:
                    fill_bg = "#F8FAFC"
                    val_txt, val_cls = "1", "km-val1"
                elif func.dc_mask & bit:
                    fill_bg = "#FFFBEB"
                    val_txt, val_cls = "×", "km-valx"
                else:
                    fill_bg = "#FFFFFF"
                    val_txt, val_cls = "0", "km-val0"
                svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" '
                    f'fill="{fill_bg}" stroke="#CBD5E1" stroke-width="1"/>'
                )
                svg.append(
                    f'<text x="{cx + cell - 6:.1f}" y="{cy + 13:.1f}" text-anchor="end" class="km-idx">{m}</text>'
                )
                svg.append(
                    f'<text x="{cx + cell / 2:.1f}" y="{cy + cell / 2 + 6:.1f}" text-anchor="middle" class="{val_cls}">'
                    f"{val_txt}</text>"
                )

        # Draw group loops belonging to this panel
        for idx, c in enumerate(cubes):
            color = _GROUP_COLORS[idx % len(_GROUP_COLORS)]
            # Check if this cube touches cells in this panel
            hits = [
                [False for _ in range(n_cols)]
                for _ in range(n_rows)
            ]
            any_hit = False
            for ri, (rval, _) in enumerate(rows):
                for ci, (cval, _) in enumerate(cols):
                    m = (extra_val << local_n) | (rval << col_bits) | cval
                    if c.covers_point(m):
                        hits[ri][ci] = True
                        any_hit = True
            if not any_hit:
                continue

            row_flags = [any(hits[ri]) for ri in range(n_rows)]
            col_flags = [any(hits[ri][ci] for ri in range(n_rows)) for ci in range(n_cols)]
            r_runs = _find_contiguous_runs(row_flags)
            c_runs = _find_contiguous_runs(col_flags)
            inset = 4 + (idx % 4) * 3.0

            for rs, rlen, open_t, open_b in r_runs:
                for cs, clen, open_l, open_r in c_runs:
                    lx = ox + cs * cell + (0 if open_l else inset)
                    ly = oy + rs * cell + (0 if open_t else inset)
                    lw = clen * cell - (0 if open_l else inset) - (0 if open_r else inset)
                    lh = rlen * cell - (0 if open_t else inset) - (0 if open_b else inset)
                    if lw < 6 or lh < 6:
                        continue
                    prim = _loop_path(
                        lx, ly, lw, lh,
                        open_l=open_l, open_r=open_r, open_t=open_t, open_b=open_b,
                        r=9.0,
                    )
                    svg.append(
                        f'{prim} fill="{color}" fill-opacity="0.09" stroke="{color}" '
                        f'stroke-width="2.4" class="km-loop" data-group="{idx}"/>'
                    )

        # Crisp outer border around the panel
        svg.append(
            f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{grid_w:.1f}" height="{grid_h:.1f}" '
            f'fill="none" stroke="#1E293B" stroke-width="1.6"/>'
        )

    # Legend
    if legend_items:
        leg_y0 = top_pad + panel_rows * grid_h + (panel_rows - 1) * panel_gap_y + 22
        col_w = max(120, (total_w - 28) / leg_cols)
        for i, (idx, color, label, _) in enumerate(legend_items):
            lr = i // leg_cols
            lc = i % leg_cols
            lx = 16 + lc * col_w
            ly = leg_y0 + lr * 24
            svg.append(
                f'<g class="km-leg-item" data-group="{idx}">'
                f'<rect x="{lx:.1f}" y="{ly - 10:.1f}" width="13" height="13" rx="3" fill="{color}"/>'
                f'<text x="{lx + 19:.1f}" y="{ly + 1:.1f}" class="km-leg">{html.escape(label)}</text>'
                f"</g>"
            )

    svg.append("</svg>")
    return "\n".join(svg)
