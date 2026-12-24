"""Timing waveform SVG renderer for unit-delay hazard simulation (Figure 6.4)."""

from __future__ import annotations

import html
from typing import Mapping, Sequence


def _signal_path(
    events: Sequence[tuple[int, int]],
    x0: float,
    x_step: float,
    y_hi: float,
    y_lo: float,
    t_end: int,
) -> tuple[str, list[tuple[float, float]]]:
    """Build crisp digital step path for a waveform."""
    if not events:
        return f"M {x0:.1f} {y_lo:.1f} L {x0 + t_end * x_step:.1f} {y_lo:.1f}", []
    cur_val = events[0][1]
    y = y_hi if cur_val else y_lo
    parts = [f"M {x0:.1f} {y:.1f}"]
    dip_segments: list[tuple[float, float]] = []

    for idx in range(1, len(events)):
        t, new_val = events[idx]
        x = x0 + t * x_step
        parts.append(f"L {x:.1f} {y:.1f}")
        new_y = y_hi if new_val else y_lo
        parts.append(f"L {x:.1f} {new_y:.1f}")
        # Track glitch segment if output temporarily dips after initial steady value
        if idx + 1 < len(events):
            nxt_t = events[idx + 1][0]
            if new_val != events[0][1] and events[idx + 1][1] == events[0][1]:
                dip_segments.append((x, x0 + nxt_t * x_step))
        cur_val = new_val
        y = new_y
    parts.append(f"L {x0 + t_end * x_step:.1f} {y:.1f}")
    return " ".join(parts), dip_segments


def render_waveform_svg(
    sim_data: Mapping[str, object],
    title: str = "",
) -> str:
    """Render a publication-style timing diagram SVG matching Figure 6.4."""
    toggle_var = str(sim_data["toggle_var"])
    t_end = int(sim_data["t_end"])  # type: ignore[arg-type]
    term_labels = list(sim_data["term_labels"])  # type: ignore[arg-type]
    events = dict(sim_data["events"])  # type: ignore[arg-type]
    has_glitch = bool(sim_data["has_glitch"])

    signals = [toggle_var] + term_labels + ["f"]
    left_pad = 78.0
    right_pad = 22.0
    top_pad = 30.0 if title else 16.0
    row_h = 34.0
    amp = 18.0
    x_step = 56.0
    grid_w = t_end * x_step
    width = left_pad + grid_w + right_pad
    height = top_pad + len(signals) * row_h + 26.0

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="100%" class="waveform-svg" role="img" aria-label="Dạng sóng mô phỏng">',
        "<defs><style>",
        '.wf-title{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#0F172A;font-weight:700}',
        '.wf-lbl{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#1E293B;font-weight:600}',
        '.wf-lbl-out{font-family:"JetBrains Mono",monospace;font-size:12px;fill:#DC2626;font-weight:700}',
        '.wf-tick{font-family:"JetBrains Mono",monospace;font-size:11px;fill:#64748B}',
        '.wf-grid{stroke:#E2E8F0;stroke-width:1}',
        '.wf-sig{fill:none;stroke:#2563EB;stroke-width:2.0;stroke-linejoin:round}',
        '.wf-out{fill:none;stroke:#DC2626;stroke-width:2.2;stroke-linejoin:round}',
        '.wf-out-ok{fill:none;stroke:#059669;stroke-width:2.2;stroke-linejoin:round}',
        "</style></defs>",
        f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="#FFFFFF" rx="8"/>',
    ]

    if title:
        svg.append(
            f'<text x="14" y="20" class="wf-title">{html.escape(title)}</text>'
        )

    # Vertical time grid lines
    y_grid_top = top_pad
    y_grid_bot = top_pad + len(signals) * row_h
    for t in range(t_end + 1):
        gx = left_pad + t * x_step
        svg.append(
            f'<line x1="{gx:.1f}" y1="{y_grid_top:.1f}" x2="{gx:.1f}" y2="{y_grid_bot:.1f}" class="wf-grid"/>'
        )
        svg.append(
            f'<text x="{gx:.1f}" y="{y_grid_bot + 16:.1f}" text-anchor="middle" class="wf-tick">{t}</text>'
        )

    # Draw signals
    for i, sig in enumerate(signals):
        row_top = top_pad + i * row_h
        y_hi = row_top + 6.0
        y_lo = y_hi + amp
        ev_list = list(events.get(sig, [(0, 0)]))
        path_d, dips = _signal_path(ev_list, left_pad, x_step, y_hi, y_lo, t_end)
        is_out = sig == "f"

        # Highlight glitch zone
        if is_out and has_glitch and dips:
            for dx1, dx2 in dips:
                svg.append(
                    f'<rect x="{dx1:.1f}" y="{y_hi - 3:.1f}" width="{max(4, dx2 - dx1):.1f}" '
                    f'height="{amp + 6:.1f}" fill="#FEE2E2" rx="2"/>'
                )

        lbl_cls = "wf-lbl-out" if (is_out and has_glitch) else "wf-lbl"
        sig_cls = ("wf-out" if has_glitch else "wf-out-ok") if is_out else "wf-sig"
        svg.append(
            f'<text x="{left_pad - 10:.1f}" y="{y_hi + amp / 2 + 4:.1f}" text-anchor="end" class="{lbl_cls}">'
            f"{html.escape(sig)}</text>"
        )
        svg.append(f'<path d="{path_d}" class="{sig_cls}"/>')

    svg.append("</svg>")
    return "\n".join(svg)
