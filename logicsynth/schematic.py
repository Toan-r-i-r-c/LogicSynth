"""ANSI/IEEE logic circuit schematic SVG generator (Figures 3.1 & 5.2)."""

from __future__ import annotations

import html
from .netlist import Gate, Netlist


def _gate_shape_svg(kind: str, x: float, y: float, w: float, h: float, fanin: int) -> str:
    """Return SVG markup for an ANSI/IEEE standard gate symbol centered vertically at y."""
    half = h / 2
    top = y - half
    bot = y + half
    has_bubble = kind in ("NOT", "NAND", "NOR")
    if kind == "NOT" or (kind in ("NAND", "NOR") and fanin == 1):
        # Triangle inverter (or 1-input NAND/NOR bubble symbol)
        bw = w - 10
        parts = [
            f'<path d="M {x:.1f} {top + 2:.1f} L {x + bw:.1f} {y:.1f} L {x:.1f} {bot - 2:.1f} Z" '
            f'fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8" stroke-linejoin="round"/>',
            f'<circle cx="{x + bw + 4.5:.1f}" cy="{y:.1f}" r="4.5" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8"/>',
        ]
        if kind in ("NAND", "NOR"):
            lbl = "↑" if kind == "NAND" else "↓"
            parts.append(
                f'<text x="{x + bw * 0.36:.1f}" y="{y + 3.5:.1f}" font-size="9" text-anchor="middle" '
                f'fill="#475569" font-family="JetBrains Mono,monospace">{lbl}</text>'
            )
        return "".join(parts)

    body_w = w - (9 if has_bubble else 0)
    if kind in ("AND", "NAND"):
        rx = x + body_w - half
        path = (
            f"M {x:.1f} {top:.1f} L {rx:.1f} {top:.1f} "
            f"A {half:.1f} {half:.1f} 0 0 1 {rx:.1f} {bot:.1f} "
            f"L {x:.1f} {bot:.1f} Z"
        )
        out = [f'<path d="{path}" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8" stroke-linejoin="round"/>']
        if has_bubble:
            out.append(
                f'<circle cx="{x + body_w + 4.5:.1f}" cy="{y:.1f}" r="4.5" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8"/>'
            )
        return "".join(out)

    # OR / NOR
    path = (
        f"M {x:.1f} {top:.1f} "
        f"Q {x + body_w * 0.55:.1f} {top:.1f} {x + body_w:.1f} {y:.1f} "
        f"Q {x + body_w * 0.55:.1f} {bot:.1f} {x:.1f} {bot:.1f} "
        f"Q {x + 11:.1f} {y:.1f} {x:.1f} {top:.1f} Z"
    )
    out = [f'<path d="{path}" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8" stroke-linejoin="round"/>']
    if has_bubble:
        out.append(
            f'<circle cx="{x + body_w + 4.5:.1f}" cy="{y:.1f}" r="4.5" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.8"/>'
        )
    return "".join(out)


def render_schematic_svg(net: Netlist, *, max_gates: int = 80) -> str:
    """Render a clean layered left-to-right gate schematic SVG."""
    if len(net.gates) > max_gates:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 92" width="100%">'
            f'<rect x="1" y="1" width="558" height="90" rx="8" fill="#F8FAFC" stroke="#CBD5E1"/>'
            f'<text x="280" y="42" text-anchor="middle" font-family="Be Vietnam Pro,sans-serif" '
            f'font-size="14" fill="#334155" font-weight="600">'
            f"Mạch có {len(net.gates)} cổng (lớn hơn ngưỡng hiển thị {max_gates} cổng)</text>"
            f'<text x="280" y="64" text-anchor="middle" font-family="Be Vietnam Pro,sans-serif" '
            f'font-size="12" fill="#64748B">'
            f"Hãy xem mã Verilog đầy đủ ở thẻ Verilog hoặc giảm số biến/biểu thức.</text></svg>"
        )

    # Compute topological layer (depth) for each signal
    depth: dict[str, int] = {inp: 0 for inp in net.inputs}
    for g in net.gates:
        if g.kind in ("CONST0", "CONST1"):
            depth[g.name] = 1
        else:
            depth[g.name] = max((depth.get(s, 0) for s in g.inputs), default=0) + 1

    max_layer = max(depth.values(), default=1)
    layers: dict[int, list[Gate]] = {}
    for g in net.gates:
        layers.setdefault(depth[g.name], []).append(g)

    # Layout constants
    in_x = 58.0
    rail_start = 82.0
    rail_step = 14.0
    n_inputs = len(net.inputs)
    layer_col_x0 = rail_start + max(1, n_inputs) * rail_step + 46.0
    col_gap = 128.0
    gate_w = 50.0
    gate_base_h = 34.0
    v_gap = 18.0
    top_pad = 34.0
    bot_pad = 34.0

    # Vertical positions for inputs (upper band)
    pos: dict[str, tuple[float, float]] = {}  # output pin (x, y)
    gate_box: dict[str, tuple[float, float, float, float]] = {}  # (x, y_center, w, h)
    in_spacing = 32.0
    max_gates_in_layer = max((len(v) for v in layers.values()), default=1)
    est_h = max(n_inputs * in_spacing, max_gates_in_layer * (gate_base_h + v_gap))
    height = max(180.0, top_pad + est_h + bot_pad)

    # Place inputs evenly at top-left
    input_rails: dict[str, float] = {}
    for i, inp in enumerate(net.inputs):
        iy = top_pad + 18.0 + i * in_spacing
        pos[inp] = (in_x, iy)
        input_rails[inp] = rail_start + i * rail_step

    # Place gates layer by layer
    for lvl in sorted(layers.keys()):
        gs = layers[lvl]
        heights = [max(gate_base_h, 12.0 * max(1, len(g.inputs))) for g in gs]
        total_lh = sum(heights) + v_gap * max(0, len(gs) - 1)
        cur_y = top_pad + max(0.0, (height - top_pad - bot_pad - total_lh) / 2)
        gx = layer_col_x0 + (lvl - 1) * col_gap
        for g, gh in zip(gs, heights):
            gy = cur_y + gh / 2
            gate_box[g.name] = (gx, gy, gate_w, gh)
            pos[g.name] = (gx + gate_w, gy)
            cur_y += gh + v_gap

    out_x = layer_col_x0 + max_layer * col_gap + 14.0
    width = out_x + 76.0

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="100%" class="schematic-svg" role="img" aria-label="Sơ đồ mạch {html.escape(net.library)}">',
        "<defs><style>",
        '.sc-lbl{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#0F172A;font-weight:700}',
        '.sc-out{font-family:"JetBrains Mono",monospace;font-size:13px;fill:#1D4ED8;font-weight:700}',
        '.sc-const{font-family:"JetBrains Mono",monospace;font-size:11px;fill:#475569;font-weight:700}',
        '.sc-wire{fill:none;stroke:#334155;stroke-width:1.4;stroke-linejoin:round}',
        '.sc-rail{fill:none;stroke:#64748B;stroke-width:1.25}',
        "</style></defs>",
        f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="#FFFFFF" rx="8"/>',
    ]

    # Track lowest y used by each primary input rail
    rail_max_y: dict[str, float] = {inp: pos[inp][1] for inp in net.inputs}
    wire_lines: list[str] = []
    dots: list[tuple[float, float]] = []

    # Draw wires from sources to each gate's input pins
    for g in net.gates:
        if g.kind in ("CONST0", "CONST1"):
            continue
        gx, gy, gw, gh = gate_box[g.name]
        fanin = len(g.inputs)
        lvl = depth[g.name]
        for idx, src in enumerate(g.inputs):
            pin_y = gy if fanin == 1 else (gy - gh / 2 + 8 + idx * (gh - 16) / (fanin - 1))
            if src in input_rails:
                rx = input_rails[src]
                rail_max_y[src] = max(rail_max_y[src], pin_y)
                wire_lines.append(f'<line x1="{rx:.1f}" y1="{pin_y:.1f}" x2="{gx + 3:.1f}" y2="{pin_y:.1f}" class="sc-wire"/>')
                dots.append((rx, pin_y))
            else:
                sx, sy = pos[src]
                # Orthogonal routing channel slightly ahead of the target gate
                mid_x = sx + 14.0 + ((idx * 7 + depth.get(src, 1) * 5) % 34)
                if gx - sx > 90:
                    mid_x = gx - 22.0 - (idx % 4) * 6.0
                wire_lines.append(
                    f'<path d="M {sx:.1f} {sy:.1f} L {mid_x:.1f} {sy:.1f} '
                    f'L {mid_x:.1f} {pin_y:.1f} L {gx + 3:.1f} {pin_y:.1f}" class="sc-wire"/>'
                )

    # Draw primary input labels and vertical rails
    for inp in net.inputs:
        ix, iy = pos[inp]
        rx = input_rails[inp]
        svg.append(f'<text x="{ix - 10:.1f}" y="{iy + 4:.1f}" text-anchor="end" class="sc-lbl">{html.escape(inp)}</text>')
        svg.append(f'<circle cx="{ix:.1f}" cy="{iy:.1f}" r="2.8" fill="#0F172A"/>')
        svg.append(
            f'<path d="M {ix:.1f} {iy:.1f} L {rx:.1f} {iy:.1f} L {rx:.1f} {rail_max_y[inp]:.1f}" class="sc-rail"/>'
        )

    # Draw all wires and junction dots
    svg.extend(wire_lines)
    for dx, dy in dots:
        svg.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="2.2" fill="#334155"/>')

    # Draw primary outputs
    out_names = list(net.outputs.keys())
    for oi, oname in enumerate(out_names):
        src = net.outputs[oname]
        sx, sy = pos[src]
        target_y = sy
        if len(out_names) > 1 and src in input_rails:
            target_y = top_pad + 20.0 + oi * 28.0
        if src in input_rails:
            rx = input_rails[src]
            svg.append(f'<line x1="{rx:.1f}" y1="{sy:.1f}" x2="{out_x:.1f}" y2="{target_y:.1f}" class="sc-wire"/>')
            svg.append(f'<circle cx="{rx:.1f}" cy="{sy:.1f}" r="2.2" fill="#334155"/>')
        else:
            svg.append(
                f'<path d="M {sx:.1f} {sy:.1f} L {out_x:.1f} {sy:.1f}" class="sc-wire"/>'
            )
            target_y = sy
        svg.append(f'<circle cx="{out_x:.1f}" cy="{target_y:.1f}" r="2.8" fill="#1D4ED8"/>')
        svg.append(
            f'<text x="{out_x + 8:.1f}" y="{target_y + 4:.1f}" class="sc-out">{html.escape(oname)}</text>'
        )

    # Draw gates on top of wire endpoints
    for g in net.gates:
        gx, gy, gw, gh = gate_box[g.name]
        if g.kind in ("CONST0", "CONST1"):
            val = "0" if g.kind == "CONST0" else "1"
            svg.append(
                f'<rect x="{gx:.1f}" y="{gy - 12:.1f}" width="32" height="24" rx="5" '
                f'fill="#F1F5F9" stroke="#0F172A" stroke-width="1.5"/>'
            )
            svg.append(
                f'<text x="{gx + 16:.1f}" y="{gy + 4:.1f}" text-anchor="middle" class="sc-const">{val}</text>'
            )
        else:
            svg.append(_gate_shape_svg(g.kind, gx, gy, gw, gh, len(g.inputs)))

    svg.append("</svg>")
    return "\n".join(svg)
