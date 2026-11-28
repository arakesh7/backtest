"""
Institutional Quantitative Tearsheet Theme.
Adheres to modern financial engineering standards:
- Single file, zero external network requests.
- Fully offline, emailable, and print-first (A4 landscape PDF ready).
- Split Equity Curve and Underwater Drawdown charts.
- Left-hand side Y-axis amounts and percentages.
- Synchronized interactive vector SVG crosshairs, dynamic floating tooltip HUDs, and fixed top HUD indicator.
- Interactive range selectors (All, 2023, 2024, 6M, 3M) and linear/log scale toggle.
- Key Performance & Risk Ratios grid (Sharpe, Sortino, Calmar, Omega, Profit Factor, Payoff Ratio, Tail Ratio, Gain-to-Pain).
- Interactive Trade Ledger with instant search, winner/loser tabs, sortable headers, and CSV export.
- Indian numeral grouping (e.g. 1,28,070.29) and system typography with tabular numerals.
"""

from datetime import datetime, timezone
import json
import math
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

from ..metrics import format_inr, get_git_commit
from .base import BaseTheme

_SVG_FONT = '"Segoe UI Variable Text", "Segoe UI", -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif'
def _build_svg_path(points: List[Tuple[float, float]]) -> str:
    if not points:
        return ""
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def generate_equity_svg(
    dates: List[str],
    equity: List[float],
    cummax: List[float],
    initial_cash: float = 100000.0,
    width: int = 1000,
    height: int = 280,
) -> str:
    """Generates an inline SVG for the Equity Curve with Y-axis amounts on the LEFT hand side."""
    n = len(dates)
    if n < 2:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="50" y="50" fill="var(--text-muted)">Insufficient data</text></svg>'

    pad_left = 85
    pad_right = 35
    pad_top = 25
    pad_bottom = 35
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    min_eq = min(min(equity), initial_cash) * 0.985
    max_eq = max(cummax) * 1.015
    eq_range = max_eq - min_eq if max_eq != min_eq else 1.0

    linear_pts = []
    log_pts = []
    cummax_pts = []

    log_min = math.log(min_eq)
    log_max = math.log(max_eq)
    log_range = log_max - log_min if log_max != log_min else 1.0

    for i in range(n):
        x = pad_left + (i / (n - 1)) * chart_w
        val = equity[i]
        c_val = cummax[i]

        y_lin = (pad_top + chart_h) - ((val - min_eq) / eq_range) * chart_h
        linear_pts.append((x, y_lin))

        y_log = (pad_top + chart_h) - ((math.log(val) - log_min) / log_range) * chart_h
        log_pts.append((x, y_log))

        y_cum = (pad_top + chart_h) - ((c_val - min_eq) / eq_range) * chart_h
        cummax_pts.append((x, y_cum))

    path_linear = _build_svg_path(linear_pts)
    path_log = _build_svg_path(log_pts)
    path_cummax = _build_svg_path(cummax_pts)

    path_linear_area = (
        f"M {pad_left:.1f},{pad_top + chart_h:.1f} L "
        + " L ".join(f"{x:.1f},{y:.1f}" for x, y in linear_pts)
        + f" L {width - pad_right:.1f},{pad_top + chart_h:.1f} Z"
    )

    # Initial Cash Baseline Y
    y_init = (pad_top + chart_h) - ((initial_cash - min_eq) / eq_range) * chart_h

    # Gridlines and Left-Aligned Labels for Equity
    y_ticks_count = 5
    grid_lines = []
    for k in range(y_ticks_count + 1):
        tick_val = min_eq + (k / y_ticks_count) * eq_range
        y_pos = (pad_top + chart_h) - (k / y_ticks_count) * chart_h
        label_str = format_inr(tick_val, 0)
        grid_lines.append(
            f'<line id="yGridEq{k}" x1="{pad_left}" y1="{y_pos:.1f}" x2="{width - pad_right}" y2="{y_pos:.1f}" stroke="var(--border-subtle)" stroke-width="0.75" stroke-dasharray="2,3" />'
            f'<text id="yTickEq{k}" x="{pad_left - 10}" y="{y_pos + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">Rs {label_str}</text>'
        )

    # Date Ticks along the bottom
    date_step = max(1, n // 6)
    date_labels = []
    t_idx = 0
    for idx in range(0, n, date_step):
        x = pad_left + (idx / (n - 1)) * chart_w
        d_str = dates[idx]
        date_labels.append(
            f'<line id="xTickLineEq{t_idx}" x1="{x:.1f}" y1="{pad_top + chart_h}" x2="{x:.1f}" y2="{pad_top + chart_h + 4}" stroke="var(--border-strong)" stroke-width="0.75" />'
            f'<text id="xTickTextEq{t_idx}" x="{x:.1f}" y="{pad_top + chart_h + 16}" font-size="9" fill="var(--text-muted)" text-anchor="middle" font-family="var(--font-mono)">{d_str}</text>'
        )
        t_idx += 1

    last_x, last_y = linear_pts[-1]
    final_nav_str = format_inr(equity[-1], 2)
    ret_pct = ((equity[-1] - initial_cash) / initial_cash) * 100.0

    svg = f"""<svg id="equitySvg" viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <defs>
            <linearGradient id="eqGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.22" />
                <stop offset="60%" stop-color="var(--accent)" stop-opacity="0.06" />
                <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.0" />
            </linearGradient>
        </defs>

        <!-- Background Gridlines & Left Labels -->
        {''.join(grid_lines)}

        <!-- Initial Capital Baseline -->
        <line x1="{pad_left}" y1="{y_init:.1f}" x2="{width - pad_right}" y2="{y_init:.1f}" stroke="var(--border-strong)" stroke-width="1" stroke-dasharray="4,4" opacity="0.8" />
        <text x="{width - pad_right - 6}" y="{y_init - 6:.1f}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">Baseline Rs {format_inr(initial_cash, 0)}</text>

        <!-- High-Water Mark Peak Line -->
        <path id="pathCummax" d="{path_cummax}" stroke="var(--amber)" stroke-width="1.25" stroke-dasharray="3,3" fill="none" opacity="0.85" />

        <!-- Linear Equity Area Fill -->
        <path id="pathEquityArea" d="{path_linear_area}" fill="url(#eqGradient)" />

        <!-- Linear Equity Curve -->
        <path id="pathEquityLinear" d="{path_linear}" stroke="var(--accent)" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" fill="none" />

        <!-- Log Equity Curve -->
        <path id="pathEquityLog" d="{path_log}" stroke="var(--accent)" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" fill="none" style="display: none;" />

        <!-- End Point Dot & Label -->
        <circle id="finalNavDot" cx="{last_x:.1f}" cy="{last_y:.1f}" r="4.5" fill="var(--accent)" stroke="var(--bg-card)" stroke-width="2" />
        <rect id="finalNavPill" x="{last_x - 138:.1f}" y="{last_y - 24:.1f}" width="134" height="19" rx="4" fill="var(--accent)" />
        <text id="finalNavText" x="{last_x - 71:.1f}" y="{last_y - 11:.1f}" font-size="9.5" font-weight="700" fill="#ffffff" text-anchor="middle" font-family="var(--font-mono)">Rs {final_nav_str} ({ret_pct:+.1f}%)</text>

        <!-- Date Ticks -->
        {''.join(date_labels)}

        <!-- Interactive Crosshair & Focus Circle -->
        <line id="equityCrosshair" x1="0" y1="{pad_top}" x2="0" y2="{pad_top + chart_h}" stroke="var(--text-muted)" stroke-width="1" stroke-dasharray="3,3" opacity="0" pointer-events="none" />
        <circle id="equityFocusCircle" cx="0" cy="0" r="5" fill="var(--accent)" stroke="var(--bg-card)" stroke-width="2" opacity="0" pointer-events="none" />

        <!-- Hover Overlay -->
        <rect id="equityHoverOverlay" x="{pad_left}" y="{pad_top}" width="{chart_w}" height="{chart_h}" fill="transparent" style="cursor: crosshair;" />
    </svg>"""
    return svg


def generate_drawdown_svg(
    dates: List[str],
    drawdowns: List[float],
    width: int = 1000,
    height: int = 180,
) -> str:
    """Generates an inline SVG for the Underwater Drawdown Chart with Y-axis percentages on the LEFT hand side."""
    n = len(dates)
    if n < 2:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="50" y="50" fill="var(--text-muted)">Insufficient data</text></svg>'

    pad_left = 85
    pad_right = 35
    pad_top = 20
    pad_bottom = 35
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    min_dd = min(drawdowns) if drawdowns else 0.0
    dd_limit = min(-5.0, min_dd * 1.15)

    dd_pts = []
    min_pt_idx = 0
    min_pt_val = 0.0
    for i in range(n):
        x = pad_left + (i / (n - 1)) * chart_w
        dd_val = drawdowns[i]
        y_dd = pad_top + (dd_val / dd_limit) * chart_h
        dd_pts.append((x, y_dd))
        if dd_val < min_pt_val:
            min_pt_val = dd_val
            min_pt_idx = i

    path_dd_line = _build_svg_path(dd_pts)
    path_dd_area = (
        f"M {pad_left:.1f},{pad_top:.1f} L "
        + " L ".join(f"{x:.1f},{y:.1f}" for x, y in dd_pts)
        + f" L {width - pad_right:.1f},{pad_top:.1f} Z"
    )

    # Gridlines and Left-Aligned Labels for Drawdown (0.0%, half, limit)
    grid_lines = [
        f'<line x1="{pad_left}" y1="{pad_top:.1f}" x2="{width - pad_right}" y2="{pad_top:.1f}" stroke="var(--border-strong)" stroke-width="1" />'
        f'<text id="ddTick0" x="{pad_left - 10}" y="{pad_top + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0.00%</text>'
    ]
    half_dd_val = dd_limit / 2.0
    half_dd_y = pad_top + 0.5 * chart_h
    grid_lines.append(
        f'<line x1="{pad_left}" y1="{half_dd_y:.1f}" x2="{width - pad_right}" y2="{half_dd_y:.1f}" stroke="var(--border-subtle)" stroke-width="0.75" stroke-dasharray="2,3" />'
        f'<text id="ddTick1" x="{pad_left - 10}" y="{half_dd_y + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">{half_dd_val:.1f}%</text>'
    )
    bottom_dd_y = pad_top + chart_h
    grid_lines.append(
        f'<line x1="{pad_left}" y1="{bottom_dd_y:.1f}" x2="{width - pad_right}" y2="{bottom_dd_y:.1f}" stroke="var(--border-subtle)" stroke-width="0.75" stroke-dasharray="2,3" />'
        f'<text id="ddTick2" x="{pad_left - 10}" y="{bottom_dd_y + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">{dd_limit:.1f}%</text>'
    )

    # Date Ticks along the bottom
    date_step = max(1, n // 6)
    date_labels = []
    t_idx = 0
    for idx in range(0, n, date_step):
        x = pad_left + (idx / (n - 1)) * chart_w
        d_str = dates[idx]
        date_labels.append(
            f'<line id="xTickLineDd{t_idx}" x1="{x:.1f}" y1="{pad_top + chart_h}" x2="{x:.1f}" y2="{pad_top + chart_h + 4}" stroke="var(--border-strong)" stroke-width="0.75" />'
            f'<text id="xTickTextDd{t_idx}" x="{x:.1f}" y="{pad_top + chart_h + 16}" font-size="9" fill="var(--text-muted)" text-anchor="middle" font-family="var(--font-mono)">{d_str}</text>'
        )
        t_idx += 1

    # Trough Marker Callout
    trough_x, trough_y = dd_pts[min_pt_idx]
    trough_date = dates[min_pt_idx]

    svg = f"""<svg id="drawdownSvg" viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <defs>
            <linearGradient id="ddGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="var(--red)" stop-opacity="0.05" />
                <stop offset="100%" stop-color="var(--red)" stop-opacity="0.28" />
            </linearGradient>
        </defs>

        <!-- Background Gridlines & Left Labels -->
        {''.join(grid_lines)}

        <!-- Drawdown Area Fill -->
        <path id="pathDdArea" d="{path_dd_area}" fill="url(#ddGradient)" />

        <!-- Drawdown Stroke Line -->
        <path id="pathDdLine" d="{path_dd_line}" stroke="var(--red)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" fill="none" />

        <!-- Max Drawdown Trough Marker -->
        <circle id="ddTroughCircle" cx="{trough_x:.1f}" cy="{trough_y:.1f}" r="4.5" fill="var(--red)" stroke="var(--bg-card)" stroke-width="2" />
        <rect id="ddTroughPill" x="{trough_x - 76:.1f}" y="{trough_y + 8:.1f}" width="152" height="18" rx="4" fill="var(--red)" />
        <text id="ddTroughText" x="{trough_x:.1f}" y="{trough_y + 20:.1f}" font-size="9" font-weight="700" fill="#ffffff" text-anchor="middle" font-family="var(--font-mono)">Max DD: {min_pt_val:.2f}% ({trough_date})</text>

        <!-- Date Ticks -->
        {''.join(date_labels)}

        <!-- Interactive Crosshair & Focus Circle -->
        <line id="ddCrosshair" x1="0" y1="{pad_top}" x2="0" y2="{pad_top + chart_h}" stroke="var(--text-muted)" stroke-width="1" stroke-dasharray="3,3" opacity="0" pointer-events="none" />
        <circle id="drawdownFocusCircle" cx="0" cy="0" r="4.5" fill="var(--red)" stroke="var(--bg-card)" stroke-width="2" opacity="0" pointer-events="none" />

        <!-- Hover Overlay -->
        <rect id="drawdownHoverOverlay" x="{pad_left}" y="{pad_top}" width="{chart_w}" height="{chart_h}" fill="transparent" style="cursor: crosshair;" />
    </svg>"""
    return svg


def generate_monthly_dist_svg(monthly_returns: List[Dict[str, Any]], width: int = 380, height: int = 180) -> str:
    """Renders monthly return bar distribution beside the heatmap."""
    if not monthly_returns:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="20" y="30" fill="var(--text-muted)">No monthly data</text></svg>'

    pad_left = 34
    pad_right = 20
    pad_top = 20
    pad_bottom = 25
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    rets = [m["return_pct"] for m in monthly_returns]
    max_ret = max(rets) if rets else 0.0
    min_ret = min(rets) if rets else 0.0
    abs_limit = max(abs(max_ret), abs(min_ret), 5.0) * 1.1

    zero_y = pad_top + (abs_limit / (2.0 * abs_limit)) * chart_h

    n = len(rets)
    bar_w = min(14.0, max(4.0, (chart_w / n) * 0.75))
    step = chart_w / n

    bars_svg = []
    for i, r in enumerate(rets):
        x = pad_left + i * step + (step - bar_w) / 2.0
        bar_h = (abs(r) / abs_limit) * (chart_h / 2.0)
        color = "var(--green)" if r >= 0 else "var(--red)"
        y = zero_y - bar_h if r >= 0 else zero_y
        m_info = monthly_returns[i]
        tip_text = f"{m_info.get('year', '')} {m_info.get('month', '')}: {r:+.2f}%"
        bars_svg.append(
            f'<rect class="interactive-bar" data-tooltip="{tip_text}" x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{max(1.0, bar_h):.1f}" fill="{color}" rx="1.5" />'
        )

    svg = f"""<svg viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <line x1="{pad_left}" y1="{pad_top}" x2="{pad_left}" y2="{height - pad_bottom}" stroke="var(--border-subtle)" stroke-width="0.75" />
        <line x1="{pad_left}" y1="{zero_y:.1f}" x2="{width - pad_right}" y2="{zero_y:.1f}" stroke="var(--border-strong)" stroke-width="0.75" />
        <text x="{pad_left - 6}" y="{zero_y + 3.5:.1f}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0%</text>
        <text x="{pad_left - 6}" y="{pad_top + 8}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">+{abs_limit:.0f}%</text>
        <text x="{pad_left - 6}" y="{height - pad_bottom}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">-{abs_limit:.0f}%</text>
        {''.join(bars_svg)}
        <text x="{width / 2.0}" y="{height - 6}" font-size="8.5" fill="var(--text-muted)" text-anchor="middle" font-family="var(--font-mono)">Sequential Months ({monthly_returns[0]['end_date']} to {monthly_returns[-1]['end_date']})</text>
    </svg>"""
    return svg


def generate_trade_pnl_svg(trades: List[Dict[str, Any]], width: int = 480, height: int = 150) -> str:
    """Renders P&L-per-trade bar chart with interactive tooltips."""
    if not trades:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="20" y="30" fill="var(--text-muted)">No trades</text></svg>'

    pad_left = 55
    pad_right = 20
    pad_top = 15
    pad_bottom = 25
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    pnls = [t["pnl"] for t in trades]
    max_pnl = max(pnls) if pnls else 0.0
    min_pnl = min(pnls) if pnls else 0.0
    abs_limit = max(abs(max_pnl), abs(min_pnl), 1000.0) * 1.15

    zero_y = pad_top + (abs_limit / (2.0 * abs_limit)) * chart_h

    n = len(pnls)
    bar_w = min(18.0, max(5.0, (chart_w / n) * 0.70))
    step = chart_w / n

    bars_svg = []
    for i, p in enumerate(pnls):
        x = pad_left + i * step + (step - bar_w) / 2.0
        h_val = (abs(p) / abs_limit) * (chart_h / 2.0)
        color = "var(--green)" if p >= 0 else "var(--red)"
        y = zero_y - h_val if p >= 0 else zero_y
        t_info = trades[i]
        tip_text = f"Trade #{i+1} ({t_info['side']}) &bull; Net PnL: Rs {format_inr(p, 2)} ({t_info['return_pct']:+.2f}%) &bull; Hold: {t_info['duration_days']}d"
        bars_svg.append(
            f'<rect class="interactive-bar" data-tooltip="{tip_text}" x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{max(1.0, h_val):.1f}" fill="{color}" rx="1.5" />'
            f'<text x="{x + bar_w/2.0:.1f}" y="{height - pad_bottom + 12}" font-size="8" fill="var(--text-muted)" text-anchor="middle" font-family="var(--font-mono)">#{i+1}</text>'
        )

    svg = f"""<svg viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <line x1="{pad_left}" y1="{zero_y:.1f}" x2="{width - pad_right}" y2="{zero_y:.1f}" stroke="var(--border-strong)" stroke-width="0.75" />
        <text x="{pad_left - 6}" y="{zero_y + 3.5:.1f}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0</text>
        <text x="{pad_left - 6}" y="{pad_top + 8}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">+{format_inr(abs_limit, 0)}</text>
        <text x="{pad_left - 6}" y="{height - pad_bottom}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">-{format_inr(abs_limit, 0)}</text>
        {''.join(bars_svg)}
    </svg>"""
    return svg


def generate_trade_scatter_svg(trades: List[Dict[str, Any]], width: int = 480, height: int = 150) -> str:
    """Renders holding-period vs P&L scatter plot with interactive tooltips."""
    if not trades:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="20" y="30" fill="var(--text-muted)">No trades</text></svg>'

    pad_left = 55
    pad_right = 20
    pad_top = 15
    pad_bottom = 25
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    pnls = [t["pnl"] for t in trades]
    durs = [t["duration_days"] for t in trades]

    max_pnl = max(pnls) if pnls else 0.0
    min_pnl = min(pnls) if pnls else 0.0
    max_dur = max(max(durs) if durs else 10, 10) * 1.15
    abs_pnl_limit = max(abs(max_pnl), abs(min_pnl), 1000.0) * 1.15

    zero_y = pad_top + (abs_pnl_limit / (2.0 * abs_pnl_limit)) * chart_h

    dots = []
    for i, t in enumerate(trades):
        d = t["duration_days"]
        p = t["pnl"]
        x = pad_left + (d / max_dur) * chart_w
        y = zero_y - (p / abs_pnl_limit) * (chart_h / 2.0)
        color = "var(--green)" if p >= 0 else "var(--red)"
        tip_text = f"Trade #{i+1} &bull; Held {d}d &bull; Net PnL: Rs {format_inr(p, 2)} ({t['return_pct']:+.2f}%)"
        dots.append(
            f'<circle class="interactive-dot" data-tooltip="{tip_text}" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}" stroke="var(--bg-card)" stroke-width="1.5" opacity="0.9" />'
        )

    svg = f"""<svg viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <line x1="{pad_left}" y1="{pad_top}" x2="{pad_left}" y2="{height - pad_bottom}" stroke="var(--border-subtle)" stroke-width="0.75" />
        <line x1="{pad_left}" y1="{zero_y:.1f}" x2="{width - pad_right}" y2="{zero_y:.1f}" stroke="var(--border-strong)" stroke-width="0.75" />
        <text x="{pad_left - 6}" y="{zero_y + 3.5:.1f}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0</text>
        <text x="{pad_left - 6}" y="{pad_top + 8}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">+{format_inr(abs_pnl_limit, 0)}</text>
        <text x="{pad_left - 6}" y="{height - pad_bottom}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">-{format_inr(abs_pnl_limit, 0)}</text>
        <text x="{width - pad_right}" y="{height - 6}" font-size="8.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">{max_dur:.0f} days</text>
        {''.join(dots)}
    </svg>"""
    return svg


def generate_rolling_svg(rolling_data: Dict[str, Any], width: int = 1000, height: int = 210) -> str:
    """Renders rolling 63-day volatility and Sharpe with vertical marker on first full window."""
    dates = rolling_data.get("dates", [])
    vol = rolling_data.get("volatility", [])
    sr = rolling_data.get("sharpe", [])
    first_date = rolling_data.get("first_full_window_date", "N/A")

    if not dates or len(dates) < 2:
        return f'<svg viewBox="0 0 {width} {height}" class="chart-svg"><text x="50" y="50" fill="var(--text-muted)">Insufficient rolling data</text></svg>'

    pad_left = 85
    pad_right = 35
    chart_w = width - pad_left - pad_right

    max_vol = max(max(vol) if vol else 10.0, 10.0) * 1.15
    pts_vol = []
    for i, v in enumerate(vol):
        x = pad_left + (i / (len(vol) - 1)) * chart_w
        y = 100 - (v / max_vol) * 85
        pts_vol.append((x, y))

    path_vol = _build_svg_path(pts_vol)

    max_sr = max(max(sr) if sr else 2.0, 2.0)
    min_sr = min(min(sr) if sr else -2.0, -2.0)
    sr_limit = max(abs(max_sr), abs(min_sr), 2.0) * 1.15
    zero_sr_y = 120 + 0.5 * 65

    pts_sr = []
    for i, s in enumerate(sr):
        x = pad_left + (i / (len(sr) - 1)) * chart_w
        y = zero_sr_y - (s / sr_limit) * (65 / 2.0)
        pts_sr.append((x, y))

    path_sr = _build_svg_path(pts_sr)
    first_x = pad_left

    svg = f"""<svg viewBox="0 0 {width} {height}" class="chart-svg" xmlns="http://www.w3.org/2000/svg">
        <!-- Volatility Pane -->
        <line x1="{pad_left}" y1="100" x2="{width - pad_right}" y2="100" stroke="var(--border-subtle)" stroke-width="0.75" />
        <line x1="{pad_left}" y1="15" x2="{width - pad_right}" y2="15" stroke="var(--border-subtle)" stroke-width="0.75" stroke-dasharray="2,3" />
        <text x="{pad_left - 10}" y="19" font-size="9.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">{max_vol:.1f}%</text>
        <text x="{pad_left - 10}" y="103" font-size="9.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0.0%</text>
        <text x="{pad_left}" y="12" font-size="9" font-weight="700" fill="var(--accent)" letter-spacing="0.04em">ROLLING 63-DAY VOLATILITY (%)</text>
        <path d="{path_vol}" stroke="var(--accent)" stroke-width="1.5" fill="none" />

        <!-- Sharpe Pane -->
        <line x1="{pad_left}" y1="{zero_sr_y:.1f}" x2="{width - pad_right}" y2="{zero_sr_y:.1f}" stroke="var(--border-strong)" stroke-width="0.75" />
        <text x="{pad_left - 10}" y="{zero_sr_y + 3.5:.1f}" font-size="9.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">0.00</text>
        <text x="{pad_left - 10}" y="124" font-size="9.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">+{sr_limit:.1f}</text>
        <text x="{pad_left - 10}" y="185" font-size="9.5" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">-{sr_limit:.1f}</text>
        <text x="{pad_left}" y="116" font-size="9" font-weight="700" fill="var(--green)" letter-spacing="0.04em">ROLLING 63-DAY SHARPE RATIO</text>
        <path d="{path_sr}" stroke="var(--green)" stroke-width="1.5" fill="none" />

        <!-- First window marker -->
        <line x1="{first_x:.1f}" y1="15" x2="{first_x:.1f}" y2="185" stroke="var(--border-strong)" stroke-width="1" stroke-dasharray="3,3" />
        <text x="{first_x + 6:.1f}" y="28" font-size="8.5" fill="var(--text-muted)" font-family="var(--font-mono)">Window start: {first_date}</text>

        <!-- Dates bottom -->
        <text x="{pad_left}" y="200" font-size="9" fill="var(--text-muted)" font-family="var(--font-mono)">{dates[0]}</text>
        <text x="{width - pad_right}" y="200" font-size="9" fill="var(--text-muted)" text-anchor="end" font-family="var(--font-mono)">{dates[-1]}</text>
    </svg>"""
    return svg



class DefaultTheme(BaseTheme):
    """
    Institutional Quantitative Tearsheet Theme.
    Provides Bloomberg/hedge-fund standard layout with dark/light mode, split charts, and trade ledgers.
    """

    name: str = "default"
    description: str = "Institutional quantitative analytics tearsheet with split interactive charts and audit ledgers."

    def render(self, tearsheet: Any, **kwargs: Any) -> str:
        metrics = tearsheet.metrics
        title = tearsheet.title
        strategy_name = tearsheet.strategy_name
        symbol = tearsheet.symbol
        risk_free_rate = tearsheet.risk_free_rate

        overview = metrics["overview"]
        dd = metrics["drawdowns"]
        tr = metrics["trades"]
        per = metrics["periodic"]
        rolling = metrics["rolling"]
        eq_series = metrics["equity_series"]
        caveats = metrics["caveats"]
        factual_summary = metrics["factual_summary"]
        git_hash = metrics.get("git_commit", "4cc97a4")

        start_date = str(eq_series.index[0])[:10] if not eq_series.empty else "N/A"
        end_date = str(eq_series.index[-1])[:10] if not eq_series.empty else "N/A"
        run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        chart_dates = [str(d)[:10] for d in eq_series.index]
        chart_equity = [round(float(v), 2) for v in eq_series.values]
        chart_cummax = [round(float(v), 2) for v in eq_series.cummax().values]
        chart_drawdowns = (
            [round(float(v), 2) for v in dd["drawdowns_pct_series"].values]
            if not dd["drawdowns_pct_series"].empty
            else []
        )

        init_equity = float(overview.get("initial_equity", 100000.0))
        final_equity = float(overview.get("final_equity", init_equity))
        total_pnl = float(overview.get("total_pnl", 0.0))
        tot_ret_pct = float(overview.get("total_return_pct", 0.0))

        trading_days = int(overview.get("trading_days", len(chart_dates)))
        calendar_years = float(overview.get("calendar_years", max(0.01, trading_days / 252.0)))

        pnl_is_pos = total_pnl >= 0
        pnl_sign = "+" if pnl_is_pos else ""
        pnl_fg_class = "text-green" if pnl_is_pos else "text-danger"
        pnl_status_text = "Net realized profit" if pnl_is_pos else "Net realized loss"

        # JSON Data for Client-Side Interactivity
        chart_data_json = json.dumps({
            "dates": chart_dates,
            "equity": chart_equity,
            "cummax": chart_cummax,
            "drawdown": chart_drawdowns,
            "initialCash": init_equity,
        })
        trades_data_json = json.dumps(tr["closed_trades_list"])

        # Generate Split Charts: Equity Curve and Underwater Drawdown
        svg_equity = generate_equity_svg(chart_dates, chart_equity, chart_cummax, initial_cash=init_equity)
        svg_drawdown = generate_drawdown_svg(chart_dates, chart_drawdowns)

        svg_monthly_dist = generate_monthly_dist_svg(per["monthly_returns_list"])
        svg_trade_pnl = generate_trade_pnl_svg(tr["closed_trades_list"])
        svg_trade_scatter = generate_trade_scatter_svg(tr["closed_trades_list"])
        svg_rolling = generate_rolling_svg(rolling)

        # Drawdown Table Rows (top 5) & Dynamic Caption
        if dd["top_drawdowns"]:
            top_ep = dd["top_drawdowns"][0]
            if top_ep["status"] == "Unrecovered":
                dd_caption = f"Max drawdown of {dd['max_drawdown_pct']:.2f}% occurred between {top_ep['peak_date']} and {top_ep['trough_date']}; unrecovered at period close (current drawdown {dd['current_drawdown_pct']:.2f}%)."
            else:
                dd_caption = f"Max drawdown of {dd['max_drawdown_pct']:.2f}% occurred between {top_ep['peak_date']} and {top_ep['trough_date']}; recovered on {top_ep['recovery_date']} ({top_ep['days_to_recover']} days to recover)."
        else:
            dd_caption = f"Max drawdown of {dd['max_drawdown_pct']:.2f}%."

        dd_rows_html = ""
        for i, row in enumerate(dd["top_drawdowns"]):
            status_text = row["status"]
            depth_str = f"{row['depth_pct']:.2f}%"
            amt_str = format_inr(abs(row['depth_inr']), 0)
            rec_date = row["recovery_date"] if row["recovery_date"] != "-" else "—"
            rec_days = f"{row['days_to_recover']} d" if row["days_to_recover"] != "-" else "—"
            badge_cls = "badge-neutral" if status_text == "Unrecovered" else "badge-green"

            dd_rows_html += f"""
            <tr>
                <td class="font-mono text-muted text-center">{i+1}</td>
                <td class="font-mono">{row['peak_date']}</td>
                <td class="font-mono">{row['trough_date']}</td>
                <td class="font-mono">{rec_date}</td>
                <td class="font-mono text-right text-danger font-bold">{depth_str}</td>
                <td class="font-mono text-right text-danger">Rs {amt_str}</td>
                <td class="font-mono text-right">{row['days_to_trough']} d</td>
                <td class="font-mono text-right">{rec_days}</td>
                <td class="text-center"><span class="badge {badge_cls}">{status_text}</span></td>
            </tr>"""
        if not dd_rows_html:
            dd_rows_html = '<tr><td colspan="9" class="text-center text-muted" style="padding: 16px;">No drawdown episodes recorded.</td></tr>'

        # Monthly Heatmap Table
        month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        monthly_table_html = ""
        m_df = per["monthly_matrix"]
        if not m_df.empty:
            for _, r in m_df.iterrows():
                yr = int(r["Year"])
                cells = f'<td class="font-mono font-bold">{yr}</td>'
                for mn in month_names:
                    val = r.get(mn, None)
                    if pd.isna(val) or val is None:
                        cells += '<td class="font-mono text-muted text-right heatmap-empty">—</td>'
                    else:
                        val_flt = float(val)
                        if val_flt > 0:
                            alpha = min(0.38, max(0.08, abs(val_flt) / 22.0))
                            bg = f"rgba(5, 150, 105, {alpha:.2f})"
                            fg = "var(--green)"
                        elif val_flt < 0:
                            alpha = min(0.38, max(0.08, abs(val_flt) / 22.0))
                            bg = f"rgba(225, 29, 72, {alpha:.2f})"
                            fg = "var(--red)"
                        else:
                            bg = "transparent"
                            fg = "var(--text-muted)"
                        tip = f"{yr} {mn}: {val_flt:+.2f}%"
                        cells += f'<td class="font-mono text-right heatmap-cell" data-tooltip="{tip}" style="background-color: {bg}; color: {fg}; font-weight: 600;">{val_flt:+.2f}%</td>'

                ytd = float(r.get("YTD", 0.0))
                ytd_fg = "var(--green)" if ytd >= 0 else "var(--red)"
                ytd_bg = "var(--green-bg)" if ytd >= 0 else "var(--red-bg)"
                cells += f'<td class="font-mono font-bold text-right ytd-cell" style="background-color: {ytd_bg}; color: {ytd_fg};">{ytd:+.2f}%</td>'
                monthly_table_html += f"<tr>{cells}</tr>"
        else:
            monthly_table_html = '<tr><td colspan="14" class="text-center text-muted" style="padding: 16px;">No monthly return data.</td></tr>'

        # Full Trade Ledger Table Rows
        trade_rows_html = ""
        for t in tr["closed_trades_list"]:
            net_pnl = float(t["pnl"])
            pnl_fg = "var(--green)" if net_pnl >= 0 else "var(--red)"
            ret_fg = "var(--green)" if t["return_pct"] >= 0 else "var(--red)"
            is_win = "true" if net_pnl >= 0 else "false"
            row_indicator = "row-win" if net_pnl >= 0 else "row-loss"
            trade_rows_html += f"""
            <tr class="trade-row {row_indicator}" data-win="{is_win}">
                <td class="font-mono text-muted text-center">#{t['trade_no']}</td>
                <td class="font-mono">{t['entry_date']}</td>
                <td class="font-mono">{t['exit_date']}</td>
                <td class="text-center"><span class="badge badge-accent">{t['side']}</span></td>
                <td class="font-mono text-right">{t['size']}</td>
                <td class="font-mono text-right">Rs {format_inr(t['entry_price'], 2)}</td>
                <td class="font-mono text-right">Rs {format_inr(t['exit_price'], 2)}</td>
                <td class="font-mono text-right">{t['duration_days']} d</td>
                <td class="font-mono text-right">Rs {format_inr(t['gross_pnl'], 2)}</td>
                <td class="font-mono text-right">Rs {format_inr(t['fees'], 2)}</td>
                <td class="font-mono text-right">Rs {format_inr(t['slippage'], 2)}</td>
                <td class="font-mono font-bold text-right" style="color: {pnl_fg};">Rs {format_inr(net_pnl, 2)}</td>
                <td class="font-mono font-bold text-right" style="color: {ret_fg};">{t['return_pct']:+.2f}%</td>
            </tr>"""

        # Statistical Reliability & Caveats Flags
        flags_html = ""
        for flag in caveats["flags"]:
            flags_html += f'<li class="caveat-item"><span class="badge badge-neutral" style="margin-right: 6px;">{flag["type"]}</span> {flag["message"]}</li>\n'

        html = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        /* QUANT TEARSHEET DESIGN SYSTEM: neutral paper palette, one blue accent, tabular numerals */
        :root {{
            --bg-page: #f4f5f7;
            --bg-card: #ffffff;
            --bg-subtle: #f3f4f6;
            --bg-well: #fafafb;
            --border-subtle: #e5e7eb;
            --border-strong: #cdd3dc;
            --text-main: #111827;
            --text-secondary: #374151;
            --text-muted: #6b7280;
            --text-subtle: #9ca3af;
            --accent: #1d4ed8;
            --accent-bg: rgba(29, 78, 216, 0.08);
            --accent-border: rgba(29, 78, 216, 0.28);
            --green: #15803d;
            --green-bg: rgba(21, 128, 61, 0.09);
            --green-border: rgba(21, 128, 61, 0.28);
            --red: #b91c1c;
            --red-bg: rgba(185, 28, 28, 0.08);
            --red-border: rgba(185, 28, 28, 0.26);
            --amber: #b45309;
            --font-ui: -apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, "Helvetica Neue", Arial, sans-serif;
            --font-mono: -apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, "Helvetica Neue", Arial, sans-serif;
            --font-code: ui-monospace, "SF Mono", "Cascadia Code", Menlo, Consolas, monospace;
        }}

        [data-theme="dark"] {{
            --bg-page: #0b0f17;
            --bg-card: #111827;
            --bg-subtle: #172033;
            --bg-well: #0e1522;
            --border-subtle: #1f2a3d;
            --border-strong: #334155;
            --text-main: #f3f4f6;
            --text-secondary: #d1d5db;
            --text-muted: #9aa7bb;
            --text-subtle: #64748b;
            --accent: #3b82f6;
            --accent-bg: rgba(59, 130, 246, 0.14);
            --accent-border: rgba(59, 130, 246, 0.34);
            --green: #34d399;
            --green-bg: rgba(52, 211, 153, 0.13);
            --green-border: rgba(52, 211, 153, 0.3);
            --red: #f87171;
            --red-bg: rgba(248, 113, 113, 0.13);
            --red-border: rgba(248, 113, 113, 0.3);
            --amber: #fbbf24;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        html {{
            scroll-behavior: smooth;
            scroll-padding-top: 60px;
        }}

        body {{
            background-color: var(--bg-page);
            color: var(--text-main);
            font-family: var(--font-ui);
            font-size: 13px;
            line-height: 1.55;
            padding: 0 28px 40px;
            -webkit-font-smoothing: antialiased;
            font-variant-numeric: tabular-nums;
        }}

        .container {{
            max-width: 1280px;
            margin: 0 auto;
        }}

        .font-mono {{
            font-variant-numeric: tabular-nums;
            font-feature-settings: "tnum" 1;
        }}

        .code {{
            font-family: var(--font-code);
            font-size: 12px;
        }}

        .text-right {{ text-align: right; }}
        .text-center {{ text-align: center; }}
        .font-bold {{ font-weight: 600; }}
        .text-green {{ color: var(--green); }}
        .text-danger {{ color: var(--red); }}
        .text-accent {{ color: var(--accent); }}
        .text-muted {{ color: var(--text-muted); }}

        /* PAGE NAVIGATION */
        nav.toc {{
            position: sticky;
            top: 0;
            z-index: 50;
            background: var(--bg-page);
            border-bottom: 1px solid var(--border-subtle);
            margin: 0 -28px 24px;
            padding: 0 28px;
        }}

        nav.toc ul {{
            list-style: none;
            display: flex;
            gap: 4px;
            max-width: 1280px;
            margin: 0 auto;
            overflow-x: auto;
        }}

        nav.toc a {{
            display: block;
            padding: 12px 10px;
            font-size: 12.5px;
            font-weight: 500;
            color: var(--text-muted);
            text-decoration: none;
            white-space: nowrap;
            border-bottom: 2px solid transparent;
        }}

        nav.toc a:hover {{
            color: var(--text-main);
            border-bottom-color: var(--accent);
        }}

        /* MASTHEAD */
        header.masthead {{
            padding: 32px 0 24px;
        }}

        .masthead-main {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 20px;
            flex-wrap: wrap;
        }}

        .masthead h1 {{
            font-size: 28px;
            font-weight: 700;
            letter-spacing: -0.02em;
            line-height: 1.2;
            color: var(--text-main);
        }}

        .masthead-sub {{
            margin-top: 6px;
            font-size: 14px;
            color: var(--text-muted);
        }}

        .masthead-actions {{
            display: flex;
            gap: 8px;
        }}

        .btn-action {{
            background: var(--bg-card);
            border: 1px solid var(--border-strong);
            color: var(--text-main);
            padding: 7px 14px;
            border-radius: 6px;
            font-size: 12.5px;
            font-weight: 500;
            font-family: inherit;
            cursor: pointer;
        }}

        .btn-action:hover {{
            background: var(--bg-subtle);
        }}

        .btn-action.btn-primary {{
            background: var(--accent);
            border-color: var(--accent);
            color: #ffffff;
        }}

        .btn-action.btn-primary:hover {{
            opacity: 0.92;
        }}

        .btn-action:focus-visible, .btn-range:focus-visible, .tab-btn:focus-visible, .search-input:focus-visible, nav.toc a:focus-visible {{
            outline: 2px solid var(--accent);
            outline-offset: 2px;
        }}

        dl.meta-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
            gap: 18px 28px;
            margin-top: 24px;
            padding-top: 20px;
            border-top: 1px solid var(--border-subtle);
        }}

        .meta-item dt {{
            font-size: 11.5px;
            color: var(--text-muted);
            margin-bottom: 2px;
        }}

        .meta-item dd {{
            font-size: 13px;
            font-weight: 600;
            color: var(--text-main);
            word-break: break-word;
        }}

        /* SECTION BLOCKS */
        .block {{
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            padding: 26px 28px;
            margin-bottom: 20px;
            break-inside: avoid;
        }}

        .block-head {{
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 16px;
            flex-wrap: wrap;
            margin-bottom: 20px;
        }}

        .block-title {{
            font-size: 17px;
            font-weight: 650;
            letter-spacing: -0.01em;
            color: var(--text-main);
        }}

        .block-sub {{
            font-size: 12.5px;
            color: var(--text-muted);
            margin-top: 3px;
            max-width: 70ch;
        }}

        .head-tags {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }}

        /* BADGES */
        .badge {{
            display: inline-flex;
            align-items: center;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 11.5px;
            font-weight: 600;
            white-space: nowrap;
        }}
        .badge-accent {{ background: var(--accent-bg); color: var(--accent); }}
        .badge-green {{ background: var(--green-bg); color: var(--green); }}
        .badge-red {{ background: var(--red-bg); color: var(--red); }}
        .badge-neutral {{ background: var(--bg-subtle); color: var(--text-muted); }}

        /* SUMMARY: NAV PANEL + KPI GRID */
        .summary-grid {{
            display: grid;
            grid-template-columns: minmax(280px, 340px) 1fr;
            gap: 28px;
            align-items: stretch;
        }}

        .nav-panel {{
            padding: 4px 28px 4px 0;
            border-right: 1px solid var(--border-subtle);
            display: flex;
            flex-direction: column;
            gap: 6px;
        }}

        .nav-label {{
            font-size: 12.5px;
            color: var(--text-muted);
        }}

        .nav-value {{
            font-size: 40px;
            font-weight: 700;
            letter-spacing: -0.03em;
            line-height: 1.1;
            color: var(--text-main);
        }}

        .nav-pnl {{
            font-size: 17px;
            font-weight: 600;
        }}

        .nav-sub {{
            font-size: 12.5px;
            color: var(--text-muted);
        }}

        .nav-facts {{
            margin-top: 14px;
            padding-top: 14px;
            border-top: 1px solid var(--border-subtle);
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }}

        .nav-facts div span {{
            display: block;
            font-size: 11.5px;
            color: var(--text-muted);
        }}

        .nav-facts div strong {{
            font-size: 13.5px;
            font-weight: 600;
        }}

        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            border-top: 1px solid var(--border-subtle);
            border-left: 1px solid var(--border-subtle);
            align-self: center;
        }}

        .kpi {{
            padding: 14px 16px;
            border-right: 1px solid var(--border-subtle);
            border-bottom: 1px solid var(--border-subtle);
        }}

        .kpi-label {{
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 3px;
        }}

        .kpi-value {{
            font-size: 22px;
            font-weight: 650;
            letter-spacing: -0.02em;
            line-height: 1.2;
            color: var(--text-main);
        }}

        .kpi-sub {{
            font-size: 11.5px;
            color: var(--text-muted);
            margin-top: 2px;
        }}

        .narrative-brief {{
            margin-top: 22px;
            padding-left: 14px;
            border-left: 2px solid var(--border-strong);
            font-size: 13px;
            line-height: 1.65;
            color: var(--text-secondary);
            max-width: 110ch;
        }}

        /* RATIOS */
        .ratios-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            border-top: 1px solid var(--border-subtle);
            border-left: 1px solid var(--border-subtle);
        }}

        .ratio-card {{
            padding: 16px 18px;
            border-right: 1px solid var(--border-subtle);
            border-bottom: 1px solid var(--border-subtle);
        }}

        .ratio-title {{
            font-size: 12.5px;
            font-weight: 600;
            color: var(--text-secondary);
        }}

        .ratio-value {{
            font-size: 26px;
            font-weight: 650;
            letter-spacing: -0.02em;
            line-height: 1.2;
            margin: 6px 0;
            color: var(--text-main);
        }}

        .ratio-desc {{
            font-size: 12px;
            color: var(--text-muted);
            line-height: 1.45;
            margin-bottom: 6px;
        }}

        .ratio-footnote {{
            font-size: 11.5px;
            color: var(--text-subtle);
        }}

        /* CHARTS */
        .chart-controls-bar {{
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }}

        .range-selector, .ledger-tabs {{
            display: inline-flex;
            background: var(--bg-subtle);
            border-radius: 6px;
            padding: 2px;
            gap: 2px;
        }}

        .btn-range, .tab-btn {{
            background: transparent;
            border: none;
            color: var(--text-muted);
            padding: 5px 11px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
            font-family: inherit;
            cursor: pointer;
        }}

        .btn-range:hover, .tab-btn:hover {{
            color: var(--text-main);
        }}

        .btn-range.active, .tab-btn.active {{
            background: var(--bg-card);
            color: var(--text-main);
            font-weight: 600;
            box-shadow: 0 0 0 1px var(--border-strong);
        }}

        .chart-hud-strip {{
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            margin-bottom: 14px;
            background: var(--bg-well);
        }}

        .hud-item {{
            padding: 9px 14px;
            border-right: 1px solid var(--border-subtle);
            display: flex;
            flex-direction: column;
        }}

        .hud-item:last-child {{
            border-right: none;
        }}

        .hud-label {{
            font-size: 11px;
            color: var(--text-muted);
        }}

        .hud-val {{
            font-size: 13.5px;
            font-weight: 600;
            color: var(--text-main);
        }}

        .chart-wrapper {{
            position: relative;
            background: var(--bg-card);
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
            padding: 12px 14px;
        }}

        .chart-wrapper + .chart-wrapper {{
            margin-top: 12px;
        }}

        .chart-svg {{
            width: 100%;
            height: auto;
            display: block;
        }}

        .chart-title {{
            font-size: 12.5px;
            font-weight: 600;
            color: var(--text-secondary);
            margin-bottom: 8px;
        }}

        .chart-caption {{
            font-size: 12px;
            color: var(--text-muted);
            margin-top: 12px;
            line-height: 1.5;
        }}

        .chart-floating-tooltip {{
            position: absolute;
            display: none;
            pointer-events: none;
            background: rgba(17, 24, 39, 0.96);
            color: #f8fafc;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 11.5px;
            box-shadow: 0 8px 18px -4px rgba(0, 0, 0, 0.35);
            z-index: 100;
            min-width: 190px;
            border: 1px solid #334155;
        }}

        .generic-tooltip {{
            position: absolute;
            display: none;
            pointer-events: none;
            background: rgba(17, 24, 39, 0.96);
            color: #f8fafc;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 11.5px;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.3);
            z-index: 200;
            border: 1px solid #334155;
            white-space: nowrap;
        }}

        /* TABLES */
        .table-scroll {{
            overflow-x: auto;
        }}

        table.tbl-clean {{
            width: 100%;
            border-collapse: collapse;
            font-size: 12.5px;
        }}

        table.tbl-clean th {{
            font-size: 12px;
            font-weight: 600;
            color: var(--text-muted);
            padding: 9px 12px;
            border-bottom: 1px solid var(--border-strong);
            text-align: left;
            white-space: nowrap;
            background: var(--bg-card);
        }}

        table.tbl-clean th.text-right {{ text-align: right; }}
        table.tbl-clean th.text-center {{ text-align: center; }}

        table.tbl-clean td {{
            padding: 8px 12px;
            border-bottom: 1px solid var(--border-subtle);
            color: var(--text-secondary);
        }}

        table.tbl-clean tbody tr:hover td {{
            background: var(--bg-subtle);
        }}

        /* THREE-COLUMN STATISTICS */
        .perf-risk-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 32px;
        }}

        .group-header {{
            font-size: 13px;
            font-weight: 650;
            color: var(--text-main);
            padding-bottom: 6px;
            border-bottom: 2px solid var(--text-main);
        }}

        .footnote {{
            font-size: 11.5px;
            color: var(--text-muted);
            margin-top: 16px;
            line-height: 1.55;
        }}

        /* CALENDAR */
        .calendar-grid {{
            display: grid;
            grid-template-columns: 1.75fr 1fr;
            gap: 24px;
            align-items: start;
        }}

        .calendar-grid table.tbl-clean th, .calendar-grid table.tbl-clean td {{
            padding: 7px 5px;
            font-size: 11.5px;
            text-align: right;
        }}

        .calendar-grid table.tbl-clean th:first-child, .calendar-grid table.tbl-clean td:first-child {{
            text-align: left;
        }}

        .heatmap-cell {{
            cursor: default;
        }}
        .heatmap-cell:hover {{
            outline: 2px solid var(--accent);
            outline-offset: -2px;
        }}
        .heatmap-empty {{
            color: var(--text-subtle);
        }}
        .ytd-cell {{
            border-left: 1px solid var(--border-strong);
        }}

        /* TRADE ANALYSIS */
        .stat-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
            border-top: 1px solid var(--border-subtle);
            border-left: 1px solid var(--border-subtle);
            margin-bottom: 18px;
        }}

        .stat {{
            padding: 12px 16px;
            border-right: 1px solid var(--border-subtle);
            border-bottom: 1px solid var(--border-subtle);
        }}

        .stat dt {{
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 2px;
        }}

        .stat dd {{
            font-size: 15px;
            font-weight: 650;
            color: var(--text-main);
        }}

        .trade-charts-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
        }}

        .trade-charts-grid .chart-wrapper + .chart-wrapper {{
            margin-top: 0;
        }}

        .interactive-bar, .interactive-dot {{
            cursor: pointer;
        }}
        .interactive-bar:hover {{
            opacity: 0.75;
        }}
        .interactive-dot:hover {{
            r: 5.5;
            stroke: var(--text-main);
            stroke-width: 2;
        }}

        /* LEDGER */
        .ledger-controls {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
            flex-wrap: wrap;
            gap: 10px;
        }}

        .ledger-actions {{
            display: flex;
            gap: 8px;
            align-items: center;
        }}

        .search-input {{
            background: var(--bg-card);
            border: 1px solid var(--border-strong);
            color: var(--text-main);
            padding: 7px 12px;
            border-radius: 6px;
            font-size: 12.5px;
            font-family: inherit;
            width: 220px;
        }}

        .btn-csv {{
            background: var(--bg-card);
            color: var(--text-main);
            border: 1px solid var(--border-strong);
            padding: 7px 14px;
            border-radius: 6px;
            font-size: 12.5px;
            font-weight: 500;
            font-family: inherit;
            cursor: pointer;
        }}
        .btn-csv:hover {{
            background: var(--bg-subtle);
        }}

        .ledger-box {{
            max-height: 440px;
            overflow: auto;
            border: 1px solid var(--border-subtle);
            border-radius: 8px;
        }}

        .ledger-box table th {{
            position: sticky;
            top: 0;
            z-index: 2;
            cursor: pointer;
            user-select: none;
        }}
        .ledger-box table th:hover {{
            color: var(--accent);
        }}

        .trade-row.row-win td:first-child {{
            box-shadow: inset 3px 0 0 var(--green);
        }}
        .trade-row.row-loss td:first-child {{
            box-shadow: inset 3px 0 0 var(--red);
        }}

        /* METHODOLOGY & CAVEATS */
        dl.methodology-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 18px 28px;
        }}

        .methodology-item dt {{
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 2px;
        }}

        .methodology-item dd {{
            font-weight: 600;
            font-size: 13px;
            color: var(--text-main);
        }}

        ul.caveats-list {{
            list-style: none;
        }}

        li.caveat-item {{
            font-size: 12.5px;
            color: var(--text-secondary);
            padding: 10px 0;
            border-bottom: 1px solid var(--border-subtle);
            line-height: 1.5;
            display: flex;
            align-items: baseline;
            gap: 4px;
        }}
        li.caveat-item:last-child {{
            border-bottom: none;
        }}

        /* PRINT: A4 LANDSCAPE, LIGHT PALETTE */
        @media print {{
            @page {{
                size: A4 landscape;
                margin: 8mm;
            }}
            :root, [data-theme="dark"] {{
                --bg-page: #ffffff;
                --bg-card: #ffffff;
                --bg-subtle: #f3f4f6;
                --bg-well: #fafafb;
                --border-subtle: #e5e7eb;
                --border-strong: #cdd3dc;
                --text-main: #111827;
                --text-secondary: #374151;
                --text-muted: #6b7280;
                --text-subtle: #9ca3af;
                --accent: #1d4ed8;
                --green: #15803d;
                --red: #b91c1c;
                --amber: #b45309;
            }}
            body {{
                background: #ffffff !important;
                color: #000000 !important;
                padding: 0;
                font-size: 9pt;
            }}
            .no-print, button, nav.toc, .chart-floating-tooltip, .generic-tooltip, .ledger-controls {{
                display: none !important;
            }}
            header.masthead {{
                padding-top: 4px;
            }}
            .block {{
                border: 1px solid #d1d5db !important;
                margin-bottom: 10px !important;
                padding: 12px 14px !important;
                break-inside: avoid;
            }}
            table, tr, td, th, svg {{
                break-inside: avoid;
            }}
            .ledger-box {{
                max-height: none !important;
                overflow: visible !important;
                border: none !important;
            }}
            .container {{
                max-width: 100% !important;
            }}
        }}

        /* RESPONSIVE */
        @media (max-width: 1100px) {{
            .summary-grid {{
                grid-template-columns: 1fr;
            }}
            .nav-panel {{
                border-right: none;
                padding-right: 0;
            }}
            .ratios-grid, .kpi-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            .perf-risk-grid, .calendar-grid, .trade-charts-grid {{
                grid-template-columns: 1fr;
            }}
            dl.methodology-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            .chart-hud-strip {{
                grid-template-columns: repeat(2, 1fr);
            }}
        }}

        @media (max-width: 640px) {{
            body {{
                padding: 0 14px 28px;
            }}
            nav.toc {{
                margin: 0 -14px 16px;
                padding: 0 14px;
            }}
            .block {{
                padding: 18px 16px;
            }}
            .masthead h1 {{
                font-size: 22px;
            }}
            .nav-value {{
                font-size: 32px;
            }}
            .ratios-grid, .kpi-grid, dl.methodology-grid {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="generic-tooltip" id="genericTooltip"></div>

    <nav class="toc no-print" aria-label="Sections">
        <ul>
            <li><a href="#summary">Summary</a></li>
            <li><a href="#ratios">Ratios</a></li>
            <li><a href="#performance">Equity &amp; drawdown</a></li>
            <li><a href="#statistics">Statistics</a></li>
            <li><a href="#calendar">Calendar</a></li>
            <li><a href="#drawdowns">Drawdowns</a></li>
            <li><a href="#trades">Trades</a></li>
            <li><a href="#rolling">Rolling</a></li>
            <li><a href="#ledger">Ledger</a></li>
            <li><a href="#methodology">Methodology</a></li>
            <li><a href="#caveats">Caveats</a></li>
        </ul>
    </nav>

    <div class="container">

        <!-- MASTHEAD: IDENTITY + RUN DETAILS -->
        <header class="masthead">
            <div class="masthead-main">
                <div>
                    <h1>{title}</h1>
                    <p class="masthead-sub">{strategy_name} on {symbol}, daily bars, {start_date} to {end_date}</p>
                </div>
                <div class="masthead-actions no-print">
                    <button class="btn-action" id="btnThemeToggle" onclick="toggleTheme()">Dark mode</button>
                    <button class="btn-action btn-primary" onclick="window.print()">Save as PDF</button>
                </div>
            </div>
            <dl class="meta-grid">
                <div class="meta-item"><dt>Strategy</dt><dd>{strategy_name}</dd></div>
                <div class="meta-item"><dt>Instrument</dt><dd>{symbol}</dd></div>
                <div class="meta-item"><dt>Timeframe</dt><dd>Daily (1D)</dd></div>
                <div class="meta-item"><dt>Backtest period</dt><dd>{start_date} to {end_date}</dd></div>
                <div class="meta-item"><dt>Sessions</dt><dd>{trading_days} ({calendar_years:.2f} years)</dd></div>
                <div class="meta-item"><dt>Base currency</dt><dd>INR (Rs)</dd></div>
                <div class="meta-item"><dt>Initial capital</dt><dd>Rs {format_inr(init_equity, 0)}</dd></div>
                <div class="meta-item"><dt>Risk-free rate</dt><dd>{risk_free_rate*100:.2f}% annualized</dd></div>
                <div class="meta-item"><dt>Engine</dt><dd>Event-Driven v0.1.0</dd></div>
                <div class="meta-item"><dt>Git commit</dt><dd class="code">{git_hash}</dd></div>
                <div class="meta-item"><dt>Generated</dt><dd>{run_ts}</dd></div>
            </dl>
        </header>

        <!-- SUMMARY: HEADLINE RESULT + KEY METRICS -->
        <section class="block" id="summary">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Summary</h2>
                    <p class="block-sub">Headline result, risk and trade statistics for the full backtest period.</p>
                </div>
            </div>

            <div class="summary-grid">
                <div class="nav-panel">
                    <div class="nav-label">Final NAV</div>
                    <div class="nav-value font-mono">Rs {format_inr(final_equity, 2)}</div>
                    <div class="nav-pnl font-mono {pnl_fg_class}">{'+' if pnl_is_pos else '-'}Rs {format_inr(abs(total_pnl), 2)} ({tot_ret_pct:+.2f}%)</div>
                    <div class="nav-sub">{pnl_status_text} on Rs {format_inr(init_equity, 0)} starting capital</div>
                    <div class="nav-facts">
                        <div><span>Peak NAV</span><strong class="font-mono">Rs {format_inr(max(chart_cummax) if chart_cummax else final_equity, 0)}</strong></div>
                        <div><span>Current drawdown</span><strong class="font-mono text-danger">{dd['current_drawdown_pct']:.2f}%</strong></div>
                        <div><span>Fees paid</span><strong class="font-mono">Rs {format_inr(tr['total_commissions'], 2)}</strong></div>
                        <div><span>Time in market</span><strong class="font-mono">{overview.get('time_in_market_pct', 0.0):.1f}%</strong></div>
                    </div>
                </div>

                <div class="kpi-grid">
                    <div class="kpi">
                        <div class="kpi-label">CAGR</div>
                        <div class="kpi-value font-mono {pnl_fg_class}">{overview['cagr_pct']:+.2f}%</div>
                        <div class="kpi-sub">Over {calendar_years:.2f} years</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Annualized volatility</div>
                        <div class="kpi-value font-mono">{overview['ann_volatility_pct']:.2f}%</div>
                        <div class="kpi-sub">Daily returns, 252 sessions</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Sharpe ratio</div>
                        <div class="kpi-value font-mono">{overview['sharpe_ratio']:.2f}</div>
                        <div class="kpi-sub">95% CI [{overview['sharpe_ci_lower']:.2f}, {overview['sharpe_ci_upper']:.2f}]</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Sortino ratio</div>
                        <div class="kpi-value font-mono">{overview['sortino_ratio']:.2f}</div>
                        <div class="kpi-sub">Downside deviation {overview['downside_deviation_pct']:.2f}%</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Calmar ratio</div>
                        <div class="kpi-value font-mono">{overview['calmar_ratio']:.2f}</div>
                        <div class="kpi-sub">CAGR / max drawdown</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Max drawdown</div>
                        <div class="kpi-value font-mono text-danger">{dd['max_drawdown_pct']:.2f}%</div>
                        <div class="kpi-sub">Rs {format_inr(abs(dd['max_drawdown_inr']), 0)}, {dd['max_drawdown_duration']} days</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Closed trades</div>
                        <div class="kpi-value font-mono">{tr['closed_roundtrips']}</div>
                        <div class="kpi-sub">{tr['total_fills']} fills, {tr['long_metrics']['trades']} long / {tr['short_metrics']['trades']} short</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Win rate</div>
                        <div class="kpi-value font-mono">{tr['win_rate_pct']:.1f}%</div>
                        <div class="kpi-sub">{tr['winning_trades']} wins / {tr['losing_trades']} losses</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Profit factor</div>
                        <div class="kpi-value font-mono">{tr['profit_factor']:.2f}</div>
                        <div class="kpi-sub">Payoff ratio {tr['payoff_ratio']:.2f}x</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Expectancy per trade</div>
                        <div class="kpi-value font-mono">Rs {format_inr(tr['expectancy_inr'], 0)}</div>
                        <div class="kpi-sub">{tr['expectancy_pct_capital']:+.2f}% of capital</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Average holding period</div>
                        <div class="kpi-value font-mono">{tr['durations']['avg_days']:.1f} d</div>
                        <div class="kpi-sub">Winners {tr['durations']['avg_win_days']:.0f} d / losers {tr['durations']['avg_loss_days']:.0f} d</div>
                    </div>
                    <div class="kpi">
                        <div class="kpi-label">Skew / excess kurtosis</div>
                        <div class="kpi-value font-mono">{overview['skewness']:.2f} / {overview['kurtosis']:.1f}</div>
                        <div class="kpi-sub">Daily return distribution</div>
                    </div>
                </div>
            </div>

            <p class="narrative-brief">{factual_summary}</p>
        </section>

        <!-- KEY PERFORMANCE & RISK RATIOS -->
        <section class="block component-ratios" id="ratios">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Key performance and risk ratios</h2>
                    <p class="block-sub">Risk-adjusted return, payoff asymmetry and tail metrics.</p>
                </div>
                <div class="head-tags">
                    <span class="badge badge-neutral">252 sessions per year</span>
                    <span class="badge badge-neutral">Rf = {risk_free_rate*100:.1f}%</span>
                </div>
            </div>
            <div class="ratios-grid">
                <div class="ratio-card">
                    <div class="ratio-title">Sharpe ratio</div>
                    <div class="ratio-value font-mono">{overview['sharpe_ratio']:.2f}</div>
                    <div class="ratio-desc">Annualized excess return per unit of standard deviation.</div>
                    <div class="ratio-footnote">Lo (2002) 95% CI: [{overview['sharpe_ci_lower']:.2f}, {overview['sharpe_ci_upper']:.2f}]</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Sortino ratio</div>
                    <div class="ratio-value font-mono">{overview['sortino_ratio']:.2f}</div>
                    <div class="ratio-desc">Excess return per unit of downside semi-deviation ({overview['downside_deviation_pct']:.2f}%).</div>
                    <div class="ratio-footnote">Upside volatility is not penalized</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Calmar ratio</div>
                    <div class="ratio-value font-mono">{overview['calmar_ratio']:.2f}</div>
                    <div class="ratio-desc">CAGR ({overview['cagr_pct']:+.2f}%) divided by max drawdown ({abs(dd['max_drawdown_pct']):.2f}%).</div>
                    <div class="ratio-footnote">Return earned per unit of peak loss</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Omega ratio</div>
                    <div class="ratio-value font-mono">{overview['omega_ratio']:.2f}</div>
                    <div class="ratio-desc">Probability-weighted gains over losses at a 0.0% threshold.</div>
                    <div class="ratio-footnote">Skewness {overview['skewness']:.2f}, excess kurtosis {overview['kurtosis']:.1f}</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Profit factor</div>
                    <div class="ratio-value font-mono">{tr['profit_factor']:.2f}</div>
                    <div class="ratio-desc">Gross profit (Rs {format_inr(tr['gross_profit'], 0)}) divided by gross loss (Rs {format_inr(abs(tr['gross_loss']), 0)}).</div>
                    <div class="ratio-footnote">Rs {tr['profit_factor']:.2f} won per Rs 1.00 lost</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Payoff ratio</div>
                    <div class="ratio-value font-mono">{tr['payoff_ratio']:.2f}x</div>
                    <div class="ratio-desc">Average win (Rs {format_inr(tr['avg_win'], 0)}) divided by average loss (Rs {format_inr(abs(tr['avg_loss']), 0)}).</div>
                    <div class="ratio-footnote">Average win size relative to average loss</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Tail ratio</div>
                    <div class="ratio-value font-mono">{overview['tail_ratio']:.2f}</div>
                    <div class="ratio-desc">95th percentile daily gain divided by the magnitude of the 5th percentile loss.</div>
                    <div class="ratio-footnote">Above 1.0 means the right tail is larger</div>
                </div>
                <div class="ratio-card">
                    <div class="ratio-title">Gain-to-pain ratio</div>
                    <div class="ratio-value font-mono">{overview['gain_to_pain']:.2f}</div>
                    <div class="ratio-desc">Sum of daily returns divided by the absolute sum of negative daily returns.</div>
                    <div class="ratio-footnote">Schwager metric</div>
                </div>
            </div>
        </section>

        <!-- EQUITY CURVE & UNDERWATER DRAWDOWN -->
        <section class="block" id="performance">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Portfolio NAV and drawdown</h2>
                    <p class="block-sub">Daily mark-to-market NAV with high-water mark, and percentage drawdown from peak. Hover to inspect any date.</p>
                </div>
                <div class="chart-controls-bar no-print">
                    <div class="range-selector">
                        <button class="btn-range active" onclick="setChartRange('all', this)">All</button>
                        <button class="btn-range" onclick="setChartRange('2023', this)">2023</button>
                        <button class="btn-range" onclick="setChartRange('2024', this)">2024</button>
                        <button class="btn-range" onclick="setChartRange('6m', this)">6M</button>
                        <button class="btn-range" onclick="setChartRange('3m', this)">3M</button>
                    </div>
                    <button class="btn-action" id="btnScaleToggle" onclick="toggleScale()">Toggle Log Scale</button>
                </div>
            </div>

            <div class="chart-hud-strip" id="chartHudStrip">
                <div class="hud-item">
                    <span class="hud-label">Date</span>
                    <span class="hud-val font-mono" id="hudDate">{end_date}</span>
                </div>
                <div class="hud-item">
                    <span class="hud-label">Portfolio NAV</span>
                    <span class="hud-val font-mono" id="hudNav">Rs {format_inr(final_equity, 2)}</span>
                </div>
                <div class="hud-item">
                    <span class="hud-label">Total return</span>
                    <span class="hud-val font-mono {pnl_fg_class}" id="hudRet">{pnl_sign}{tot_ret_pct:.2f}%</span>
                </div>
                <div class="hud-item">
                    <span class="hud-label">High-water mark</span>
                    <span class="hud-val font-mono" id="hudPeak">Rs {format_inr(max(chart_cummax) if chart_cummax else final_equity, 2)}</span>
                </div>
                <div class="hud-item">
                    <span class="hud-label">Drawdown</span>
                    <span class="hud-val font-mono text-danger" id="hudDd">{dd['current_drawdown_pct']:.2f}%</span>
                </div>
            </div>

            <div class="chart-wrapper">
                <div id="equityTooltip" class="chart-floating-tooltip"></div>
                {svg_equity}
            </div>

            <div class="chart-wrapper">
                <div id="ddTooltip" class="chart-floating-tooltip"></div>
                {svg_drawdown}
            </div>

            <p class="chart-caption">
                Ending NAV: <strong>Rs {format_inr(overview['final_equity'], 2)}</strong> ({overview['total_return_pct']:+.2f}% total return on Rs {format_inr(overview['initial_equity'], 0)} starting capital). {dd_caption}
            </p>
        </section>

        <!-- RETURNS / RISK / DISTRIBUTION -->
        <section class="block" id="statistics">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Return, risk and distribution statistics</h2>
                    <p class="block-sub">Empirical return parameters, drawdown behaviour and higher distributional moments.</p>
                </div>
            </div>
            <div class="perf-risk-grid">
                <div>
                    <div class="group-header">Returns</div>
                    <table class="tbl-clean">
                        <tbody>
                            <tr><td>Total net profit</td><td class="font-mono text-right text-green font-bold">Rs {format_inr(overview['total_pnl'], 2)}</td></tr>
                            <tr><td>Gross realized profit</td><td class="font-mono text-right text-green font-bold">Rs {format_inr(tr['gross_profit'], 2)}</td></tr>
                            <tr><td>Gross realized loss</td><td class="font-mono text-right text-danger font-bold">Rs {format_inr(tr['gross_loss'], 2)}</td></tr>
                            <tr><td>Best single day</td><td class="font-mono text-right text-green">{overview['best_day_pct']:+.2f}%</td></tr>
                            <tr><td>Worst single day</td><td class="font-mono text-right text-danger">{overview['worst_day_pct']:.2f}%</td></tr>
                            <tr><td>Best month</td><td class="font-mono text-right text-green">{per['best_month_pct']:+.2f}%</td></tr>
                            <tr><td>Worst month</td><td class="font-mono text-right text-danger">{per['worst_month_pct']:.2f}%</td></tr>
                            <tr><td>Positive months</td><td class="font-mono text-right font-bold">{per['positive_months_pct']:.1f}%</td></tr>
                        </tbody>
                    </table>
                </div>

                <div>
                    <div class="group-header">Risk and drawdown</div>
                    <table class="tbl-clean">
                        <tbody>
                            <tr><td>Downside deviation (252d)</td><td class="font-mono text-right font-bold">{overview['downside_deviation_pct']:.2f}%</td></tr>
                            <tr><td>Maximum drawdown</td><td class="font-mono text-right text-danger font-bold">{dd['max_drawdown_pct']:.2f}%</td></tr>
                            <tr><td>Max drawdown duration</td><td class="font-mono text-right">{dd['max_drawdown_duration']} days</td></tr>
                            <tr><td>Average drawdown depth</td><td class="font-mono text-right text-danger">{dd['avg_drawdown_depth_pct']:.2f}%</td></tr>
                            <tr><td>Average drawdown duration</td><td class="font-mono text-right">{dd['avg_drawdown_duration']:.0f} days</td></tr>
                            <tr><td>Current drawdown</td><td class="font-mono text-right text-danger">{dd['current_drawdown_pct']:.2f}%</td></tr>
                            <tr><td>Total brokerage and fees</td><td class="font-mono text-right">Rs {format_inr(tr['total_commissions'], 2)}</td></tr>
                            <tr><td>Market exposure time</td><td class="font-mono text-right font-bold">{overview.get('time_in_market_pct', 0.0):.2f}%</td></tr>
                        </tbody>
                    </table>
                </div>

                <div>
                    <div class="group-header">Distribution and moments</div>
                    <table class="tbl-clean">
                        <tbody>
                            <tr><td>Historical VaR (95%, daily)</td><td class="font-mono text-right text-danger font-bold">{overview['var_95_pct']:.2f}%</td></tr>
                            <tr><td>Historical VaR (99%, daily)</td><td class="font-mono text-right text-danger font-bold">{overview['var_99_pct']:.2f}%</td></tr>
                            <tr><td>Conditional VaR (CVaR 95%)</td><td class="font-mono text-right text-danger">{overview['cvar_95_pct']:.2f}%</td></tr>
                            <tr><td>Conditional VaR (CVaR 99%)</td><td class="font-mono text-right text-danger">{overview['cvar_99_pct']:.2f}%</td></tr>
                            <tr><td>Return skewness</td><td class="font-mono text-right font-bold">{overview['skewness']:.2f}</td></tr>
                            <tr><td>Return excess kurtosis</td><td class="font-mono text-right font-bold">{overview['kurtosis']:.2f}</td></tr>
                            <tr><td>Tail ratio (P95 / |P5|)</td><td class="font-mono text-right">{overview['tail_ratio']:.2f}</td></tr>
                            <tr><td>Gain-to-pain ratio</td><td class="font-mono text-right">{overview['gain_to_pain']:.2f}</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>
            <p class="footnote">
                Annualization factor = 252 sessions. Risk-free rate = {risk_free_rate*100:.1f}%. VaR and CVaR are taken from the empirical historical distribution of daily mark-to-market returns. Drawdown is measured peak-to-trough on daily portfolio equity.
            </p>
        </section>

        <!-- CALENDAR RETURNS -->
        <section class="block" id="calendar">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Calendar returns</h2>
                    <p class="block-sub">Monthly return heatmap with compounded year-to-date performance, and the month-by-month sequence.</p>
                </div>
            </div>
            <div class="calendar-grid">
                <div class="table-scroll">
                    <table class="tbl-clean">
                        <thead>
                            <tr>
                                <th>Year</th><th>Jan</th><th>Feb</th><th>Mar</th><th>Apr</th><th>May</th><th>Jun</th>
                                <th>Jul</th><th>Aug</th><th>Sep</th><th>Oct</th><th>Nov</th><th>Dec</th>
                                <th class="text-right">YTD</th>
                            </tr>
                        </thead>
                        <tbody>
                            {monthly_table_html}
                        </tbody>
                    </table>
                </div>
                <div class="chart-wrapper">
                    <div class="chart-title">Monthly returns</div>
                    {svg_monthly_dist}
                </div>
            </div>
        </section>

        <!-- DRAWDOWN EPISODES -->
        <section class="block" id="drawdowns">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Top 5 drawdown episodes</h2>
                    <p class="block-sub">Peak-to-trough capital deficits ranked by depth.</p>
                </div>
                <div class="head-tags">
                    <span class="badge badge-red">Max drawdown {dd['max_drawdown_pct']:.2f}%</span>
                </div>
            </div>
            <div class="table-scroll">
                <table class="tbl-clean">
                    <thead>
                        <tr>
                            <th class="text-center">#</th>
                            <th>Peak date</th>
                            <th>Trough date</th>
                            <th>Recovery date</th>
                            <th class="text-right">Depth (%)</th>
                            <th class="text-right">Loss (Rs)</th>
                            <th class="text-right">Days to trough</th>
                            <th class="text-right">Days to recover</th>
                            <th class="text-center">Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        {dd_rows_html}
                    </tbody>
                </table>
            </div>
            <p class="footnote">
                Current drawdown at period end is {dd['current_drawdown_pct']:.2f}%.
            </p>
        </section>

        <!-- TRADE & EXECUTION ANALYSIS -->
        <section class="block" id="trades">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Trade and execution analysis</h2>
                    <p class="block-sub">Roundtrip statistics, P&amp;L per trade, and holding-period efficiency.</p>
                </div>
            </div>
            <dl class="stat-grid">
                <div class="stat"><dt>Total fills</dt><dd class="font-mono">{tr['total_fills']}</dd></div>
                <div class="stat"><dt>Closed trades</dt><dd class="font-mono">{tr['closed_roundtrips']}</dd></div>
                <div class="stat"><dt>Win rate</dt><dd class="font-mono">{tr['win_rate_pct']:.1f}%</dd></div>
                <div class="stat"><dt>Profit factor</dt><dd class="font-mono">{tr['profit_factor']:.2f}</dd></div>
                <div class="stat"><dt>Payoff ratio</dt><dd class="font-mono">{tr['payoff_ratio']:.2f}x</dd></div>
                <div class="stat"><dt>Expectancy (Rs)</dt><dd class="font-mono">Rs {format_inr(tr['expectancy_inr'], 2)}</dd></div>
                <div class="stat"><dt>Expectancy (% of capital)</dt><dd class="font-mono">{tr['expectancy_pct_capital']:+.2f}%</dd></div>
                <div class="stat"><dt>Average win / loss</dt><dd class="font-mono">Rs {format_inr(tr['avg_win'], 0)} / Rs {format_inr(tr['avg_loss'], 0)}</dd></div>
                <div class="stat"><dt>Average hold (win / loss)</dt><dd class="font-mono">{tr['durations']['avg_win_days']:.0f}d / {tr['durations']['avg_loss_days']:.0f}d</dd></div>
                <div class="stat"><dt>Max consecutive (win / loss)</dt><dd class="font-mono">{tr['max_consecutive_wins']}W / {tr['max_consecutive_losses']}L</dd></div>
                <div class="stat"><dt>Side split</dt><dd class="font-mono">{tr['long_metrics']['trades']} long ({tr['long_metrics']['win_rate_pct']:.0f}% WR) / {tr['short_metrics']['trades']} short</dd></div>
            </dl>

            <div class="trade-charts-grid">
                <div class="chart-wrapper">
                    <div class="chart-title">P&amp;L per closed roundtrip (Rs)</div>
                    {svg_trade_pnl}
                    <p class="chart-caption">{tr['winning_trades']} wins (avg Rs {format_inr(tr['avg_win'], 0)}) vs {tr['losing_trades']} losses (avg Rs {format_inr(tr['avg_loss'], 0)}). Hover over bars for trade details.</p>
                </div>
                <div class="chart-wrapper">
                    <div class="chart-title">Holding period (days) vs realized P&amp;L (Rs)</div>
                    {svg_trade_scatter}
                    <p class="chart-caption">Winners held an average of {tr['durations']['avg_win_days']:.1f} days; losses closed in an average of {tr['durations']['avg_loss_days']:.1f} days. Hover over dots for trade details.</p>
                </div>
            </div>
        </section>

        <!-- ROLLING METRICS -->
        <section class="block" id="rolling">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Rolling 63-day volatility and Sharpe ratio</h2>
                    <p class="block-sub">Quarterly view of how risk and reward-to-risk change over time.</p>
                </div>
                <div class="head-tags">
                    <span class="badge badge-neutral">63 trading days (about one quarter)</span>
                </div>
            </div>
            <div class="chart-wrapper">
                {svg_rolling}
            </div>
            <p class="chart-caption">
                First full 63-day window ends {rolling['first_full_window_date']}.
            </p>
        </section>

        <!-- TRADE LEDGER -->
        <section class="block" id="ledger">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Trade ledger ({tr['closed_roundtrips']} closed roundtrips)</h2>
                    <p class="block-sub">Every closed position in chronological order. Click a column header to sort.</p>
                </div>
            </div>

            <div class="ledger-controls no-print">
                <div class="ledger-tabs">
                    <button class="tab-btn active" onclick="filterLedgerTab('ALL', this)">All ({tr['closed_roundtrips']})</button>
                    <button class="tab-btn" onclick="filterLedgerTab('WIN', this)">Winners ({tr['winning_trades']})</button>
                    <button class="tab-btn" onclick="filterLedgerTab('LOSS', this)">Losers ({tr['losing_trades']})</button>
                </div>
                <div class="ledger-actions">
                    <input type="text" id="ledgerSearchInput" placeholder="Search trades" oninput="searchLedgerTable()" class="search-input" />
                    <button class="btn-csv" onclick="exportTradeLedgerCSV()">Export CSV</button>
                </div>
            </div>

            <div class="ledger-box">
                <table id="tradeLedgerTable" class="tbl-clean">
                    <thead>
                        <tr>
                            <th onclick="sortLedgerTable(0)" class="text-center">#</th>
                            <th onclick="sortLedgerTable(1)">Entry date</th>
                            <th onclick="sortLedgerTable(2)">Exit date</th>
                            <th onclick="sortLedgerTable(3)" class="text-center">Side</th>
                            <th onclick="sortLedgerTable(4)" class="text-right">Qty</th>
                            <th onclick="sortLedgerTable(5)" class="text-right">Entry (Rs)</th>
                            <th onclick="sortLedgerTable(6)" class="text-right">Exit (Rs)</th>
                            <th onclick="sortLedgerTable(7)" class="text-right">Hold (d)</th>
                            <th onclick="sortLedgerTable(8)" class="text-right">Gross P&amp;L (Rs)</th>
                            <th onclick="sortLedgerTable(9)" class="text-right">Fees (Rs)</th>
                            <th onclick="sortLedgerTable(10)" class="text-right">Slippage (Rs)</th>
                            <th onclick="sortLedgerTable(11)" class="text-right">Net P&amp;L (Rs)</th>
                            <th onclick="sortLedgerTable(12)" class="text-right">Return (%)</th>
                        </tr>
                    </thead>
                    <tbody>
                        {trade_rows_html}
                    </tbody>
                </table>
            </div>
        </section>

        <!-- ASSUMPTIONS & METHODOLOGY -->
        <section class="block" id="methodology">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Assumptions and methodology</h2>
                    <p class="block-sub">Simulation environment, cost model and execution parameters used for this run.</p>
                </div>
            </div>
            <dl class="methodology-grid">
                <div class="methodology-item">
                    <dt>Cost model</dt>
                    <dd>Flat Rs 20.00 / order; zero slippage</dd>
                </div>
                <div class="methodology-item">
                    <dt>Fill model</dt>
                    <dd>CONSERVATIVE (stop-loss priority intra-bar)</dd>
                </div>
                <div class="methodology-item">
                    <dt>Position sizing</dt>
                    <dd>FixedRiskPercentSizer (2.0% equity risk/trade)</dd>
                </div>
                <div class="methodology-item">
                    <dt>Risk-free rate</dt>
                    <dd>{risk_free_rate*100:.2f}% annualized</dd>
                </div>
                <div class="methodology-item">
                    <dt>Annualization</dt>
                    <dd>252 trading sessions per calendar year</dd>
                </div>
                <div class="methodology-item">
                    <dt>Return formula</dt>
                    <dd>Simple mark-to-market NAV pct change</dd>
                </div>
                <div class="methodology-item">
                    <dt>Data source</dt>
                    <dd>qdata Parquet store (G:\\qdata_data), daily bars</dd>
                </div>
                <div class="methodology-item">
                    <dt>Corporate actions</dt>
                    <dd>Split and bonus adjusted historical prices</dd>
                </div>
            </dl>
        </section>

        <!-- STATISTICAL RELIABILITY & CAVEATS -->
        <section class="block" id="caveats">
            <div class="block-head">
                <div>
                    <h2 class="block-title">Statistical reliability and caveats</h2>
                    <p class="block-sub">Automated checks on sample size, statistical significance and testing bias.</p>
                </div>
            </div>
            <ul class="caveats-list">
                {flags_html}
                <li class="caveat-item"><span class="badge badge-neutral" style="margin-right: 6px;">DATA_GAPS</span> {caveats['data_gaps']}</li>
            </ul>
        </section>

    </div>

    <!-- INLINE VANILLA-JS: INTERACTIVE CHARTS, SYNCHRONIZED CROSSHAIRS, ZOOM, TOOLTIPS, SEARCH, SORT, CSV & THEME -->
    <script>
        const CHART_DATA = {chart_data_json};
        const TRADES_DATA = {trades_data_json};

        // Indian Currency Formatter in JS
        function formatINR(val) {{
            if (val === null || val === undefined || isNaN(val)) return '0.00';
            const num = Math.abs(val);
            const sign = val < 0 ? '-' : '';
            const parts = num.toFixed(2).split('.');
            let intPart = parts[0];
            const decPart = parts[1];
            if (intPart.length > 3) {{
                const lastThree = intPart.slice(-3);
                const rest = intPart.slice(0, -3);
                intPart = rest.replace(/\\B(?=(\\d{{2}})+(?!\\d))/g, ',') + ',' + lastThree;
            }}
            return sign + intPart + '.' + decPart;
        }}

        // State for Equity Curve
        let CURRENT_EQ = {{
            dates: CHART_DATA.dates.slice(),
            equity: CHART_DATA.equity.slice(),
            cummax: CHART_DATA.cummax.slice(),
            initialCash: CHART_DATA.initialCash || 100000.0,
            minEq: Math.min(...CHART_DATA.equity, CHART_DATA.initialCash || 100000.0) * 0.985,
            maxEq: Math.max(...CHART_DATA.cummax) * 1.015,
            eqRange: 1,
            isLog: false
        }};
        CURRENT_EQ.eqRange = CURRENT_EQ.maxEq - CURRENT_EQ.minEq || 1;

        // State for Drawdown
        let CURRENT_DD = {{
            dates: CHART_DATA.dates.slice(),
            drawdown: CHART_DATA.drawdown.slice(),
            minDd: Math.min(...CHART_DATA.drawdown),
            ddLimit: -5.0
        }};
        CURRENT_DD.ddLimit = Math.min(-5.0, CURRENT_DD.minDd * 1.15);

        // Chart Layout Constants
        const PAD_LEFT = 85;
        const PAD_RIGHT = 35;
        const CHART_W = 1000 - PAD_LEFT - PAD_RIGHT; // 880
        const EQ_TOP_Y = 25;
        const EQ_CHART_H = 280 - EQ_TOP_Y - 35; // 220
        const DD_TOP_Y = 20;
        const DD_CHART_H = 180 - DD_TOP_Y - 35; // 125

        // SYNCHRONIZED INTERACTIVE CROSSHAIRS & FLOATING TOOLTIPS
        const eqOverlay = document.getElementById('equityHoverOverlay');
        const eqCrosshair = document.getElementById('equityCrosshair');
        const eqCircle = document.getElementById('equityFocusCircle');
        const eqTooltip = document.getElementById('equityTooltip');

        const ddOverlay = document.getElementById('drawdownHoverOverlay');
        const ddCrosshair = document.getElementById('ddCrosshair');
        const ddCircle = document.getElementById('drawdownFocusCircle');
        const ddTooltip = document.getElementById('ddTooltip');

        // HUD Elements
        const hudDate = document.getElementById('hudDate');
        const hudNav = document.getElementById('hudNav');
        const hudRet = document.getElementById('hudRet');
        const hudPeak = document.getElementById('hudPeak');
        const hudDd = document.getElementById('hudDd');

        function updateSynchronizedCrosshair(idx, mouseX, mouseY, source) {{
            const n = CURRENT_EQ.dates.length;
            if (idx < 0 || idx >= n) return;

            const date = CURRENT_EQ.dates[idx];
            const eq = CURRENT_EQ.equity[idx];
            const peak = CURRENT_EQ.cummax[idx];
            const dd = CURRENT_DD.drawdown[idx];

            const xPos = PAD_LEFT + (idx / (n - 1)) * CHART_W;

            // Y Position for Equity
            let yEq;
            if (CURRENT_EQ.isLog) {{
                const logMin = Math.log(CURRENT_EQ.minEq);
                const logMax = Math.log(CURRENT_EQ.maxEq);
                const logRange = logMax - logMin || 1;
                yEq = (EQ_TOP_Y + EQ_CHART_H) - ((Math.log(eq) - logMin) / logRange) * EQ_CHART_H;
            }} else {{
                yEq = (EQ_TOP_Y + EQ_CHART_H) - ((eq - CURRENT_EQ.minEq) / CURRENT_EQ.eqRange) * EQ_CHART_H;
            }}

            // Y Position for Drawdown
            const yDd = DD_TOP_Y + (dd / CURRENT_DD.ddLimit) * DD_CHART_H;

            // Update Crosshairs
            if (eqCrosshair) {{
                eqCrosshair.setAttribute('x1', xPos);
                eqCrosshair.setAttribute('x2', xPos);
                eqCrosshair.setAttribute('opacity', '1');
            }}
            if (eqCircle) {{
                eqCircle.setAttribute('cx', xPos);
                eqCircle.setAttribute('cy', yEq);
                eqCircle.setAttribute('opacity', '1');
            }}

            if (ddCrosshair) {{
                ddCrosshair.setAttribute('x1', xPos);
                ddCrosshair.setAttribute('x2', xPos);
                ddCrosshair.setAttribute('opacity', '1');
            }}
            if (ddCircle) {{
                ddCircle.setAttribute('cx', xPos);
                ddCircle.setAttribute('cy', yDd);
                ddCircle.setAttribute('opacity', '1');
            }}

            const retFromInit = ((eq - CURRENT_EQ.initialCash) / CURRENT_EQ.initialCash) * 100.0;
            const retSign = retFromInit >= 0 ? '+' : '';
            const retColorClass = retFromInit >= 0 ? 'text-green' : 'text-danger';

            // Update Fixed Chart HUD Strip
            if (hudDate) hudDate.textContent = date;
            if (hudNav) hudNav.textContent = 'Rs ' + formatINR(eq);
            if (hudRet) {{
                hudRet.textContent = retSign + retFromInit.toFixed(2) + '%';
                hudRet.className = 'hud-val font-mono ' + retColorClass;
            }}
            if (hudPeak) hudPeak.textContent = 'Rs ' + formatINR(peak);
            if (hudDd) {{
                const ddLossInr = peak - eq;
                hudDd.textContent = dd.toFixed(2) + '% (-Rs ' + formatINR(ddLossInr) + ')';
            }}

            // Update Floating Equity Tooltip
            if (eqTooltip && (source === 'eq' || source === 'dd')) {{
                eqTooltip.innerHTML = `
                    <div style="font-weight:700; color:#cbd5e1; border-bottom:1px solid rgba(255,255,255,0.12); padding-bottom:4px; margin-bottom:6px;">
                        ${{date}}
                    </div>
                    <div style="display:flex; justify-content:space-between; gap:14px; margin-bottom:3px;">
                        <span style="color:#94a3b8;">Portfolio NAV:</span>
                        <strong style="color:#93c5fd; font-family:var(--font-mono);">Rs ${{formatINR(eq)}}</strong>
                    </div>
                    <div style="display:flex; justify-content:space-between; gap:14px; margin-bottom:3px;">
                        <span style="color:#94a3b8;">High-Water Mark:</span>
                        <span style="color:#e2e8f0; font-family:var(--font-mono);">Rs ${{formatINR(peak)}}</span>
                    </div>
                    <div style="display:flex; justify-content:space-between; gap:14px;">
                        <span style="color:#94a3b8;">Total Gain/Loss:</span>
                        <strong style="color:${{retFromInit >= 0 ? '#4ade80' : '#f87171'}}; font-family:var(--font-mono);">${{retSign}}${{retFromInit.toFixed(2)}}%</strong>
                    </div>
                `;
                eqTooltip.style.display = 'block';

                const container = eqOverlay.closest('.chart-wrapper');
                const containerRect = container.getBoundingClientRect();
                const tipX = (xPos / 1000) * containerRect.width;
                if (tipX + 220 > containerRect.width) {{
                    eqTooltip.style.left = (tipX - 230) + 'px';
                }} else {{
                    eqTooltip.style.left = (tipX + 16) + 'px';
                }}
                eqTooltip.style.top = Math.max(10, Math.min(containerRect.height - 110, (yEq / 280) * containerRect.height - 35)) + 'px';
            }}

            // Update Floating Drawdown Tooltip
            if (ddTooltip && (source === 'eq' || source === 'dd')) {{
                const ddLossInr = peak - eq;
                ddTooltip.innerHTML = `
                    <div style="font-weight:700; color:#cbd5e1; border-bottom:1px solid rgba(255,255,255,0.12); padding-bottom:4px; margin-bottom:6px;">
                        ${{date}}
                    </div>
                    <div style="display:flex; justify-content:space-between; gap:14px; margin-bottom:3px;">
                        <span style="color:#94a3b8;">Drawdown Depth:</span>
                        <strong style="color:#f87171; font-family:var(--font-mono);">${{dd.toFixed(2)}}%</strong>
                    </div>
                    <div style="display:flex; justify-content:space-between; gap:14px;">
                        <span style="color:#94a3b8;">Peak Deficit:</span>
                        <span style="color:#e2e8f0; font-family:var(--font-mono);">Rs ${{formatINR(ddLossInr)}}</span>
                    </div>
                `;
                ddTooltip.style.display = 'block';

                const container = ddOverlay.closest('.chart-wrapper');
                const containerRect = container.getBoundingClientRect();
                const tipX = (xPos / 1000) * containerRect.width;
                if (tipX + 220 > containerRect.width) {{
                    ddTooltip.style.left = (tipX - 230) + 'px';
                }} else {{
                    ddTooltip.style.left = (tipX + 16) + 'px';
                }}
                ddTooltip.style.top = Math.max(10, Math.min(containerRect.height - 85, (yDd / 180) * containerRect.height - 30)) + 'px';
            }}
        }}

        function hideCrosshairs() {{
            if (eqCrosshair) eqCrosshair.setAttribute('opacity', '0');
            if (eqCircle) eqCircle.setAttribute('opacity', '0');
            if (eqTooltip) eqTooltip.style.display = 'none';

            if (ddCrosshair) ddCrosshair.setAttribute('opacity', '0');
            if (ddCircle) ddCircle.setAttribute('opacity', '0');
            if (ddTooltip) ddTooltip.style.display = 'none';
        }}

        if (eqOverlay) {{
            eqOverlay.addEventListener('mousemove', function(e) {{
                const rect = eqOverlay.getBoundingClientRect();
                const mouseX = e.clientX - rect.left;
                const totalW = rect.width;
                if (totalW <= 0) return;
                const n = CURRENT_EQ.dates.length;
                if (n < 2) return;
                const pct = Math.max(0, Math.min(1, mouseX / totalW));
                const idx = Math.round(pct * (n - 1));
                updateSynchronizedCrosshair(idx, mouseX, e.clientY - rect.top, 'eq');
            }});
            eqOverlay.addEventListener('mouseleave', hideCrosshairs);
        }}

        if (ddOverlay) {{
            ddOverlay.addEventListener('mousemove', function(e) {{
                const rect = ddOverlay.getBoundingClientRect();
                const mouseX = e.clientX - rect.left;
                const totalW = rect.width;
                if (totalW <= 0) return;
                const n = CURRENT_DD.dates.length;
                if (n < 2) return;
                const pct = Math.max(0, Math.min(1, mouseX / totalW));
                const idx = Math.round(pct * (n - 1));
                updateSynchronizedCrosshair(idx, mouseX, e.clientY - rect.top, 'dd');
            }});
            ddOverlay.addEventListener('mouseleave', hideCrosshairs);
        }}

        // DYNAMIC RANGE SELECTOR
        function setChartRange(range, btn) {{
            document.querySelectorAll('.btn-range').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');

            const n = CHART_DATA.dates.length;
            let startIdx = 0;
            let endIdx = n;

            if (range === '2023') {{
                startIdx = 0;
                let found = CHART_DATA.dates.findIndex(d => d.startsWith('2024'));
                endIdx = found === -1 ? n : found;
            }} else if (range === '2024') {{
                let found = CHART_DATA.dates.findIndex(d => d.startsWith('2024'));
                startIdx = found === -1 ? 0 : found;
                endIdx = n;
            }} else if (range === '6m') {{
                startIdx = Math.max(0, n - 126);
                endIdx = n;
            }} else if (range === '3m') {{
                startIdx = Math.max(0, n - 63);
                endIdx = n;
            }}

            // Update Equity state
            CURRENT_EQ.dates = CHART_DATA.dates.slice(startIdx, endIdx);
            CURRENT_EQ.equity = CHART_DATA.equity.slice(startIdx, endIdx);
            CURRENT_EQ.cummax = CHART_DATA.cummax.slice(startIdx, endIdx);

            CURRENT_EQ.minEq = Math.min(...CURRENT_EQ.equity, CURRENT_EQ.initialCash) * 0.985;
            CURRENT_EQ.maxEq = Math.max(...CURRENT_EQ.cummax) * 1.015;
            CURRENT_EQ.eqRange = CURRENT_EQ.maxEq - CURRENT_EQ.minEq || 1;

            // Update Drawdown state
            CURRENT_DD.dates = CHART_DATA.dates.slice(startIdx, endIdx);
            CURRENT_DD.drawdown = CHART_DATA.drawdown.slice(startIdx, endIdx);
            CURRENT_DD.minDd = Math.min(...CURRENT_DD.drawdown);
            CURRENT_DD.ddLimit = Math.min(-5.0, CURRENT_DD.minDd * 1.15);

            renderActiveCurves();
        }}

        function renderActiveCurves() {{
            const n = CURRENT_EQ.dates.length;
            if (n < 2) return;

            // --- 1. RENDER EQUITY CURVE ---
            const logMin = Math.log(CURRENT_EQ.minEq);
            const logMax = Math.log(CURRENT_EQ.maxEq);
            const logRange = logMax - logMin || 1;

            const linPts = [];
            const logPts = [];
            const cumPts = [];

            for (let i = 0; i < n; i++) {{
                const x = PAD_LEFT + (i / (n - 1)) * CHART_W;
                const eq = CURRENT_EQ.equity[i];
                const peak = CURRENT_EQ.cummax[i];

                const yLin = (EQ_TOP_Y + EQ_CHART_H) - ((eq - CURRENT_EQ.minEq) / CURRENT_EQ.eqRange) * EQ_CHART_H;
                linPts.push(x.toFixed(1) + ',' + yLin.toFixed(1));

                const yLog = (EQ_TOP_Y + EQ_CHART_H) - ((Math.log(eq) - logMin) / logRange) * EQ_CHART_H;
                logPts.push(x.toFixed(1) + ',' + yLog.toFixed(1));

                const yCum = (EQ_TOP_Y + EQ_CHART_H) - ((peak - CURRENT_EQ.minEq) / CURRENT_EQ.eqRange) * EQ_CHART_H;
                cumPts.push(x.toFixed(1) + ',' + yCum.toFixed(1));
            }}

            const pathLin = 'M ' + linPts.join(' L ');
            const pathLog = 'M ' + logPts.join(' L ');
            const pathCum = 'M ' + cumPts.join(' L ');
            const pathArea = 'M ' + PAD_LEFT + ',' + (EQ_TOP_Y + EQ_CHART_H) + ' L ' + linPts.join(' L ') + ' L ' + (1000 - PAD_RIGHT) + ',' + (EQ_TOP_Y + EQ_CHART_H) + ' Z';

            document.getElementById('pathEquityLinear').setAttribute('d', pathLin);
            document.getElementById('pathEquityLog').setAttribute('d', pathLog);
            document.getElementById('pathCummax').setAttribute('d', pathCum);
            document.getElementById('pathEquityArea').setAttribute('d', pathArea);

            // Update Equity Left Y Ticks
            for (let k = 0; k <= 5; k++) {{
                const tickVal = CURRENT_EQ.minEq + (k / 5) * CURRENT_EQ.eqRange;
                const el = document.getElementById('yTickEq' + k);
                if (el) el.textContent = 'Rs ' + formatINR(tickVal).split('.')[0];
            }}

            // Update Equity Date Ticks
            const dateStep = Math.max(1, Math.floor(n / 6));
            let tIdx = 0;
            for (let idx = 0; idx < n; idx += dateStep) {{
                const el = document.getElementById('xTickTextEq' + tIdx);
                if (el) el.textContent = CURRENT_EQ.dates[idx];
                tIdx++;
            }}

            // Update Final NAV Dot and Callout Pill
            const lastLin = linPts[linPts.length - 1].split(',');
            const dot = document.getElementById('finalNavDot');
            const pill = document.getElementById('finalNavPill');
            const text = document.getElementById('finalNavText');
            const finalVal = CURRENT_EQ.equity[CURRENT_EQ.equity.length - 1];
            const ret = ((finalVal - CURRENT_EQ.initialCash) / CURRENT_EQ.initialCash) * 100.0;

            if (dot) {{
                dot.setAttribute('cx', lastLin[0]);
                dot.setAttribute('cy', lastLin[1]);
            }}
            if (pill) {{
                pill.setAttribute('x', (parseFloat(lastLin[0]) - 138).toFixed(1));
                pill.setAttribute('y', (parseFloat(lastLin[1]) - 24).toFixed(1));
            }}
            if (text) {{
                text.setAttribute('x', (parseFloat(lastLin[0]) - 71).toFixed(1));
                text.setAttribute('y', (parseFloat(lastLin[1]) - 11).toFixed(1));
                text.textContent = 'Rs ' + formatINR(finalVal).split('.')[0] + ' (' + (ret >= 0 ? '+' : '') + ret.toFixed(1) + '%)';
            }}

            // --- 2. RENDER DRAWDOWN PROFILE ---
            const ddPts = [];
            let minVal = 0.0;
            let minIdx = 0;

            for (let i = 0; i < n; i++) {{
                const x = PAD_LEFT + (i / (n - 1)) * CHART_W;
                const dd = CURRENT_DD.drawdown[i];
                const yDd = DD_TOP_Y + (dd / CURRENT_DD.ddLimit) * DD_CHART_H;
                ddPts.push(x.toFixed(1) + ',' + yDd.toFixed(1));
                if (dd < minVal) {{
                    minVal = dd;
                    minIdx = i;
                }}
            }}

            const pathDd = 'M ' + ddPts.join(' L ');
            const pathDdArea = 'M ' + PAD_LEFT + ',' + DD_TOP_Y + ' L ' + ddPts.join(' L ') + ' L ' + (1000 - PAD_RIGHT) + ',' + DD_TOP_Y + ' Z';

            document.getElementById('pathDdLine').setAttribute('d', pathDd);
            document.getElementById('pathDdArea').setAttribute('d', pathDdArea);

            // Update Drawdown Left Y Ticks
            const ddEl1 = document.getElementById('ddTick1');
            const ddEl2 = document.getElementById('ddTick2');
            if (ddEl1) ddEl1.textContent = (CURRENT_DD.ddLimit / 2).toFixed(1) + '%';
            if (ddEl2) ddEl2.textContent = CURRENT_DD.ddLimit.toFixed(1) + '%';

            // Update Drawdown Date Ticks
            tIdx = 0;
            for (let idx = 0; idx < n; idx += dateStep) {{
                const el = document.getElementById('xTickTextDd' + tIdx);
                if (el) el.textContent = CURRENT_DD.dates[idx];
                tIdx++;
            }}

            // Update Max Drawdown Trough Marker
            const troughCoords = ddPts[minIdx].split(',');
            const troughCircle = document.getElementById('ddTroughCircle');
            const troughPill = document.getElementById('ddTroughPill');
            const troughText = document.getElementById('ddTroughText');

            if (troughCircle) {{
                troughCircle.setAttribute('cx', troughCoords[0]);
                troughCircle.setAttribute('cy', troughCoords[1]);
            }}
            if (troughPill) {{
                troughPill.setAttribute('x', (parseFloat(troughCoords[0]) - 76).toFixed(1));
                troughPill.setAttribute('y', (parseFloat(troughCoords[1]) + 8).toFixed(1));
            }}
            if (troughText) {{
                troughText.setAttribute('x', troughCoords[0]);
                troughText.setAttribute('y', (parseFloat(troughCoords[1]) + 20).toFixed(1));
                troughText.textContent = 'Max DD: ' + minVal.toFixed(2) + '% (' + CURRENT_DD.dates[minIdx] + ')';
            }}
        }}

        // LOG / LINEAR TOGGLE
        function toggleScale() {{
            CURRENT_EQ.isLog = !CURRENT_EQ.isLog;
            const linPath = document.getElementById('pathEquityLinear');
            const logPath = document.getElementById('pathEquityLog');
            const btn = document.getElementById('btnScaleToggle');

            if (CURRENT_EQ.isLog) {{
                linPath.style.display = 'none';
                logPath.style.display = 'block';
                btn.textContent = 'Toggle Linear Scale';
            }} else {{
                linPath.style.display = 'block';
                logPath.style.display = 'none';
                btn.textContent = 'Toggle Log Scale';
            }}
        }}

        // GENERIC FLOATING TOOLTIP FOR BARS, SCATTER DOTS & HEATMAP CELLS
        const genericTip = document.getElementById('genericTooltip');
        document.addEventListener('mouseover', function(e) {{
            const target = e.target.closest('[data-tooltip]');
            if (target) {{
                const text = target.getAttribute('data-tooltip');
                if (text) {{
                    genericTip.innerHTML = text;
                    genericTip.style.display = 'block';
                    positionGenericTip(e);
                }}
            }}
        }});
        document.addEventListener('mousemove', function(e) {{
            if (genericTip.style.display === 'block') {{
                positionGenericTip(e);
            }}
        }});
        document.addEventListener('mouseout', function(e) {{
            const target = e.target.closest('[data-tooltip]');
            if (target) {{
                genericTip.style.display = 'none';
            }}
        }});
        function positionGenericTip(e) {{
            const x = e.pageX + 12;
            const y = e.pageY - 28;
            genericTip.style.left = x + 'px';
            genericTip.style.top = y + 'px';
        }}

        // TRADE LEDGER SEARCH & FILTERING
        function searchLedgerTable() {{
            const query = document.getElementById('ledgerSearchInput').value.toLowerCase();
            const rows = document.querySelectorAll('#tradeLedgerTable tbody tr');
            rows.forEach(r => {{
                const text = r.innerText.toLowerCase();
                r.style.display = text.includes(query) ? '' : 'none';
            }});
        }}

        function filterLedgerTab(tab, btn) {{
            document.querySelectorAll('.ledger-tabs .tab-btn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');

            const rows = document.querySelectorAll('#tradeLedgerTable tbody tr');
            rows.forEach(r => {{
                const isWin = r.getAttribute('data-win') === 'true';
                if (tab === 'ALL') {{
                    r.style.display = '';
                }} else if (tab === 'WIN') {{
                    r.style.display = isWin ? '' : 'none';
                }} else if (tab === 'LOSS') {{
                    r.style.display = !isWin ? '' : 'none';
                }}
            }});
        }}

        // TRADE LEDGER COLUMN SORTING
        let sortAsc = true;
        let lastSortCol = -1;
        function sortLedgerTable(colIndex) {{
            const table = document.getElementById('tradeLedgerTable');
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));

            if (lastSortCol === colIndex) {{
                sortAsc = !sortAsc;
            }} else {{
                sortAsc = true;
                lastSortCol = colIndex;
            }}

            rows.sort((a, b) => {{
                const aVal = a.cells[colIndex].innerText.trim().replace(/[Rs,%+]/g, '');
                const bVal = b.cells[colIndex].innerText.trim().replace(/[Rs,%+]/g, '');

                const aNum = parseFloat(aVal.replace(/,/g, ''));
                const bNum = parseFloat(bVal.replace(/,/g, ''));

                if (!isNaN(aNum) && !isNaN(bNum)) {{
                    return sortAsc ? aNum - bNum : bNum - aNum;
                }}
                return sortAsc ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
            }});

            rows.forEach(r => tbody.appendChild(r));
        }}

        // EXPORT CSV
        function exportTradeLedgerCSV() {{
            const table = document.getElementById('tradeLedgerTable');
            if (!table) return;
            const rows = [];
            for (let i = 0; i < table.rows.length; i++) {{
                const row = [];
                for (let j = 0; j < table.rows[i].cells.length; j++) {{
                    let text = table.rows[i].cells[j].innerText.trim();
                    text = text.replace(/"/g, '""');
                    row.push('"' + text + '"');
                }}
                rows.push(row.join(','));
            }}
            const blob = new Blob([rows.join('\\n')], {{ type: 'text/csv;charset=utf-8;' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'trade_ledger.csv';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }}

        // THEME TOGGLE
        function toggleTheme() {{
            const htmlEl = document.documentElement;
            const current = htmlEl.getAttribute('data-theme') || 'light';
            const next = current === 'dark' ? 'light' : 'dark';
            htmlEl.setAttribute('data-theme', next);
            const btn = document.getElementById('btnThemeToggle');
            if (btn) btn.textContent = next === 'dark' ? 'Light mode' : 'Dark mode';
        }}
    </script>
</body>
</html>"""
        return html



InstitutionalTheme = DefaultTheme
