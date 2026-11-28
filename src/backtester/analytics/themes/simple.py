"""
Simple / Minimalist Executive Tearsheet Theme.
Provides a clean, compact, print-ready executive performance summary.
"""

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

from ..metrics import format_inr
from .base import BaseTheme


class SimpleTheme(BaseTheme):
    """
    Clean, compact, minimalist tearsheet theme.
    Ideal for executive summaries, quick audits, and lightweight reporting.
    """

    name: str = "simple"
    description: str = "Clean, compact executive performance summary with minimal footprint."

    def render(self, tearsheet: Any, **kwargs: Any) -> str:
        metrics = tearsheet.metrics
        title = tearsheet.title
        strategy_name = tearsheet.strategy_name
        symbol = tearsheet.symbol
        risk_free_rate = tearsheet.risk_free_rate

        overview = metrics["overview"]
        dd = metrics["drawdowns"]
        tr = metrics["trades"]
        eq_series = metrics["equity_series"]

        start_date = str(eq_series.index[0])[:10] if not eq_series.empty else "N/A"
        end_date = str(eq_series.index[-1])[:10] if not eq_series.empty else "N/A"
        run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        init_equity = float(overview.get("initial_equity", 100000.0))
        final_equity = float(overview.get("final_equity", init_equity))
        total_pnl = float(overview.get("total_pnl", 0.0))
        tot_ret_pct = float(overview.get("total_return_pct", 0.0))
        cagr = float(overview.get("cagr_pct", 0.0))
        sharpe = float(overview.get("sharpe_ratio", 0.0))
        sortino = float(overview.get("sortino_ratio", 0.0))
        calmar = float(overview.get("calmar_ratio", 0.0))
        max_dd = float(dd.get("max_drawdown_pct", 0.0))
        win_rate = float(tr.get("win_rate_pct", 0.0))
        profit_factor = float(tr.get("profit_factor", 0.0))
        total_trades = int(tr.get("total_closed_trades", tr.get("closed_roundtrips", 0)))

        pnl_color = "var(--green)" if total_pnl >= 0 else "var(--red)"
        pnl_sign = "+" if total_pnl >= 0 else ""

        chart_dates = [str(d)[:10] for d in eq_series.index]
        chart_equity = [round(float(v), 2) for v in eq_series.values]
        n = len(chart_dates)

        # Equity curve (with high-water mark) and underwater drawdown strip, sharing one x-axis
        svg_chart = ""
        svg_dd = ""
        if n >= 2:
            width = 900
            height = 250
            pad_left = 80
            pad_right = 30
            pad_top = 16
            pad_bottom = 28
            chart_w = width - pad_left - pad_right
            chart_h = height - pad_top - pad_bottom

            peaks: List[float] = []
            run_peak = chart_equity[0]
            for v in chart_equity:
                run_peak = max(run_peak, v)
                peaks.append(run_peak)
            dd_series = [((v / p) - 1.0) * 100.0 if p else 0.0 for v, p in zip(chart_equity, peaks)]

            min_eq = min(min(chart_equity), init_equity) * 0.99
            max_eq = max(max(chart_equity), init_equity) * 1.01
            eq_range = max_eq - min_eq if max_eq != min_eq else 1.0

            def _y_eq(val: float) -> float:
                return (pad_top + chart_h) - ((val - min_eq) / eq_range) * chart_h

            pts = []
            peak_pts = []
            for i, val in enumerate(chart_equity):
                x = pad_left + (i / (n - 1)) * chart_w
                pts.append(f"{x:.1f},{_y_eq(val):.1f}")
                peak_pts.append(f"{x:.1f},{_y_eq(peaks[i]):.1f}")

            path_d = "M " + " L ".join(pts)
            peak_d = "M " + " L ".join(peak_pts)
            area_d = f"M {pad_left:.1f},{pad_top + chart_h:.1f} L " + " L ".join(pts) + f" L {width - pad_right:.1f},{pad_top + chart_h:.1f} Z"
            y_init = _y_eq(init_equity)

            grid_svg = ""
            for k in range(5):
                tick_val = min_eq + (k / 4.0) * eq_range
                y_pos = _y_eq(tick_val)
                dash = '' if k == 0 else ' stroke-dasharray="2,3"'
                grid_svg += (
                    f'<line x1="{pad_left}" y1="{y_pos:.1f}" x2="{width - pad_right}" y2="{y_pos:.1f}" stroke="var(--border)" stroke-width="0.75"{dash} />'
                    f'<text x="{pad_left - 10}" y="{y_pos + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end">Rs {format_inr(tick_val, 0)}</text>'
                )

            tick_idx = sorted({int(round(i * (n - 1) / 4.0)) for i in range(5)})
            x_labels = ""
            for ti in tick_idx:
                tx = pad_left + (ti / (n - 1)) * chart_w
                anchor = "start" if ti == tick_idx[0] else ("end" if ti == tick_idx[-1] else "middle")
                x_labels += f'<text x="{tx:.1f}" y="{pad_top + chart_h + 18}" font-size="10" fill="var(--text-muted)" text-anchor="{anchor}">{chart_dates[ti]}</text>'

            last_x = pad_left + chart_w
            last_y = _y_eq(chart_equity[-1])

            svg_chart = f"""
            <svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto; display: block; overflow: visible;" role="img" aria-label="Portfolio equity curve">
                <defs>
                    <linearGradient id="simpleGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.18" />
                        <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.0" />
                    </linearGradient>
                </defs>
                {grid_svg}
                <line x1="{pad_left}" y1="{y_init:.1f}" x2="{width - pad_right}" y2="{y_init:.1f}" stroke="var(--text-muted)" stroke-width="1" stroke-dasharray="4,4" opacity="0.7" />
                <text x="{width - pad_right}" y="{y_init - 5:.1f}" font-size="9.5" fill="var(--text-muted)" text-anchor="end">Starting capital Rs {format_inr(init_equity, 0)}</text>
                <path d="{peak_d}" fill="none" stroke="var(--amber)" stroke-width="1.25" stroke-dasharray="3,3" opacity="0.9" />
                <path d="{area_d}" fill="url(#simpleGrad)" />
                <path d="{path_d}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
                <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="4" fill="var(--accent)" stroke="var(--card)" stroke-width="2" />
                <text x="{last_x - 8:.1f}" y="{last_y - 10:.1f}" font-size="11" font-weight="600" fill="var(--text)" text-anchor="end">Rs {format_inr(chart_equity[-1], 0)}</text>
                {x_labels}
            </svg>
            """

            dd_height = 110
            dd_pad_top = 10
            dd_pad_bottom = 10
            dd_chart_h = dd_height - dd_pad_top - dd_pad_bottom
            min_dd = min(dd_series) if dd_series else 0.0
            dd_limit = min(-1.0, min_dd * 1.15)

            dd_pts = []
            trough_i = 0
            trough_v = 0.0
            for i, dv in enumerate(dd_series):
                x = pad_left + (i / (n - 1)) * chart_w
                y = dd_pad_top + (dv / dd_limit) * dd_chart_h
                dd_pts.append(f"{x:.1f},{y:.1f}")
                if dv < trough_v:
                    trough_v = dv
                    trough_i = i
            dd_line = "M " + " L ".join(dd_pts)
            dd_area = f"M {pad_left:.1f},{dd_pad_top:.1f} L " + " L ".join(dd_pts) + f" L {width - pad_right:.1f},{dd_pad_top:.1f} Z"
            trough_x = pad_left + (trough_i / (n - 1)) * chart_w
            trough_y = dd_pad_top + (trough_v / dd_limit) * dd_chart_h
            trough_anchor = "end" if trough_x > pad_left + chart_w * 0.75 else "start"
            trough_dx = -8 if trough_anchor == "end" else 8
            dd_mid = dd_limit / 2.0

            svg_dd = f"""
            <svg viewBox="0 0 {width} {dd_height}" style="width: 100%; height: auto; display: block; overflow: visible;" role="img" aria-label="Underwater drawdown">
                <defs>
                    <linearGradient id="simpleDdGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="var(--red)" stop-opacity="0.06" />
                        <stop offset="100%" stop-color="var(--red)" stop-opacity="0.30" />
                    </linearGradient>
                </defs>
                <line x1="{pad_left}" y1="{dd_pad_top}" x2="{width - pad_right}" y2="{dd_pad_top}" stroke="var(--border-strong)" stroke-width="1" />
                <line x1="{pad_left}" y1="{dd_pad_top + dd_chart_h / 2:.1f}" x2="{width - pad_right}" y2="{dd_pad_top + dd_chart_h / 2:.1f}" stroke="var(--border)" stroke-width="0.75" stroke-dasharray="2,3" />
                <line x1="{pad_left}" y1="{dd_pad_top + dd_chart_h}" x2="{width - pad_right}" y2="{dd_pad_top + dd_chart_h}" stroke="var(--border)" stroke-width="0.75" stroke-dasharray="2,3" />
                <text x="{pad_left - 10}" y="{dd_pad_top + 3.5}" font-size="10" fill="var(--text-muted)" text-anchor="end">0.0%</text>
                <text x="{pad_left - 10}" y="{dd_pad_top + dd_chart_h / 2 + 3.5:.1f}" font-size="10" fill="var(--text-muted)" text-anchor="end">{dd_mid:.1f}%</text>
                <text x="{pad_left - 10}" y="{dd_pad_top + dd_chart_h + 3.5}" font-size="10" fill="var(--text-muted)" text-anchor="end">{dd_limit:.1f}%</text>
                <path d="{dd_area}" fill="url(#simpleDdGrad)" />
                <path d="{dd_line}" fill="none" stroke="var(--red)" stroke-width="1.5" stroke-linejoin="round" />
                <circle cx="{trough_x:.1f}" cy="{trough_y:.1f}" r="3.5" fill="var(--red)" stroke="var(--card)" stroke-width="1.5" />
                <text x="{trough_x + trough_dx:.1f}" y="{trough_y + 4:.1f}" font-size="10" font-weight="600" fill="var(--red)" text-anchor="{trough_anchor}">{trough_v:.2f}% on {chart_dates[trough_i]}</text>
            </svg>
            """

        # Closed Trades Summary Rows
        trade_rows = ""
        for t in tr.get("closed_trades_list", [])[-10:]:
            pnl = t.get("pnl", 0.0)
            col = "var(--green)" if pnl >= 0 else "var(--red)"
            trade_rows += f"""
            <tr>
                <td class="num idx" style="box-shadow: inset 3px 0 0 {col};">#{t.get('trade_no', '-')}</td>
                <td>{t.get('entry_date', '-')}</td>
                <td>{t.get('exit_date', '-')}</td>
                <td class="center"><span class="side">{t.get('side', '-')}</span></td>
                <td class="num">Rs {format_inr(t.get('entry_price', 0), 2)}</td>
                <td class="num">Rs {format_inr(t.get('exit_price', 0), 2)}</td>
                <td class="num strong" style="color: {col};">Rs {format_inr(pnl, 2)}</td>
                <td class="num strong" style="color: {col};">{t.get('return_pct', 0.0):+.2f}%</td>
            </tr>
            """
        if not trade_rows:
            trade_rows = '<tr><td colspan="8" class="empty">No closed trades recorded.</td></tr>'

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} (Simple Executive Theme)</title>
    <style>
        :root {{
            --bg: #f4f5f7;
            --card: #ffffff;
            --subtle: #f3f4f6;
            --border: #e5e7eb;
            --border-strong: #cdd3dc;
            --text: #111827;
            --text-secondary: #374151;
            --text-muted: #6b7280;
            --accent: #1d4ed8;
            --green: #15803d;
            --red: #b91c1c;
            --amber: #b45309;
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg: #0b0f17;
                --card: #111827;
                --subtle: #172033;
                --border: #1f2a3d;
                --border-strong: #334155;
                --text: #f3f4f6;
                --text-secondary: #d1d5db;
                --text-muted: #9aa7bb;
                --accent: #3b82f6;
                --green: #34d399;
                --red: #f87171;
                --amber: #fbbf24;
            }}
        }}
        * {{
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            margin: 0;
            padding: 32px 24px 48px;
            font-size: 13px;
            line-height: 1.55;
            font-variant-numeric: tabular-nums;
            -webkit-font-smoothing: antialiased;
        }}
        .container {{
            max-width: 1040px;
            margin: 0 auto;
        }}

        /* HEADER */
        .header {{
            padding: 0 0 22px;
        }}
        .header-top {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 16px;
            flex-wrap: wrap;
        }}
        .header-title {{
            font-size: 26px;
            font-weight: 700;
            letter-spacing: -0.02em;
            line-height: 1.2;
        }}
        .header-sub {{
            color: var(--text-muted);
            font-size: 14px;
            margin-top: 4px;
        }}
        .header-gen {{
            text-align: right;
            color: var(--text-muted);
            font-size: 12px;
        }}
        dl.meta {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
            gap: 14px 24px;
            margin: 20px 0 0;
            padding-top: 18px;
            border-top: 1px solid var(--border);
        }}
        .meta dt {{
            font-size: 11.5px;
            color: var(--text-muted);
            margin-bottom: 1px;
        }}
        .meta dd {{
            margin: 0;
            font-size: 13px;
            font-weight: 600;
        }}

        /* SUMMARY: HERO + KPIs */
        .summary {{
            display: grid;
            grid-template-columns: minmax(260px, 320px) 1fr;
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 10px;
            margin-bottom: 20px;
            overflow: hidden;
        }}
        .hero {{
            padding: 24px 26px;
            border-right: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 4px;
        }}
        .hero-label {{
            font-size: 12.5px;
            color: var(--text-muted);
        }}
        .hero-value {{
            font-size: 36px;
            font-weight: 700;
            letter-spacing: -0.03em;
            line-height: 1.1;
        }}
        .hero-pnl {{
            font-size: 16px;
            font-weight: 600;
        }}
        .hero-sub {{
            font-size: 12px;
            color: var(--text-muted);
            margin-top: 2px;
        }}
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
        }}
        .kpi {{
            padding: 16px 18px;
            border-right: 1px solid var(--border);
            border-bottom: 1px solid var(--border);
        }}
        .kpi:nth-child(4n) {{
            border-right: none;
        }}
        .kpi:nth-last-child(-n+4) {{
            border-bottom: none;
        }}
        .kpi-label {{
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 3px;
        }}
        .kpi-val {{
            font-size: 21px;
            font-weight: 650;
            letter-spacing: -0.02em;
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 11.5px;
            color: var(--text-muted);
            margin-top: 2px;
        }}

        /* CARDS */
        .card {{
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 22px 26px;
            margin-bottom: 20px;
            break-inside: avoid;
        }}
        .card-head {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 12px;
            flex-wrap: wrap;
            margin-bottom: 16px;
        }}
        .card-title {{
            font-size: 16px;
            font-weight: 650;
            letter-spacing: -0.01em;
        }}
        .legend {{
            display: flex;
            gap: 16px;
            font-size: 12px;
            color: var(--text-muted);
        }}
        .legend span {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }}
        .legend i {{
            display: inline-block;
            width: 14px;
            height: 0;
            border-top: 2px solid var(--accent);
        }}
        .legend i.hwm {{
            border-top: 2px dashed var(--amber);
        }}
        .legend i.base {{
            border-top: 1px dashed var(--text-muted);
        }}
        .chart-sep {{
            margin-top: 6px;
            padding-top: 10px;
            border-top: 1px solid var(--border);
        }}
        .chart-sep-label {{
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 2px;
        }}

        /* TABLE */
        .table-scroll {{
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 12.5px;
        }}
        th {{
            text-align: left;
            padding: 8px 12px;
            border-bottom: 1px solid var(--border-strong);
            color: var(--text-muted);
            font-size: 12px;
            font-weight: 600;
            white-space: nowrap;
        }}
        td {{
            padding: 9px 12px;
            border-bottom: 1px solid var(--border);
            color: var(--text-secondary);
        }}
        tbody tr:last-child td {{
            border-bottom: none;
        }}
        tbody tr:hover td {{
            background: var(--subtle);
        }}
        th.right, td.num {{
            text-align: right;
        }}
        th.center, td.center {{
            text-align: center;
        }}
        td.idx {{
            color: var(--text-muted);
        }}
        td.strong {{
            font-weight: 600;
        }}
        td.empty {{
            padding: 20px;
            text-align: center;
            color: var(--text-muted);
        }}
        .side {{
            display: inline-block;
            background: var(--subtle);
            color: var(--text-secondary);
            padding: 1px 8px;
            border-radius: 4px;
            font-size: 11.5px;
            font-weight: 600;
        }}
        .footer {{
            margin-top: 8px;
            font-size: 11.5px;
            color: var(--text-muted);
            line-height: 1.6;
        }}

        @media (max-width: 860px) {{
            .summary {{
                grid-template-columns: 1fr;
            }}
            .hero {{
                border-right: none;
                border-bottom: 1px solid var(--border);
            }}
            .kpi-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            .kpi:nth-child(4n) {{
                border-right: 1px solid var(--border);
            }}
            .kpi:nth-child(2n) {{
                border-right: none;
            }}
            .kpi:nth-last-child(-n+4) {{
                border-bottom: 1px solid var(--border);
            }}
            .kpi:nth-last-child(-n+2) {{
                border-bottom: none;
            }}
            .header-gen {{
                text-align: left;
            }}
        }}
        @media (max-width: 520px) {{
            body {{
                padding: 20px 14px 32px;
            }}
            .header-title {{
                font-size: 21px;
            }}
            .hero-value {{
                font-size: 30px;
            }}
            .card {{
                padding: 18px 16px;
            }}
        }}

        /* PRINT: A4, light palette */
        @media print {{
            @page {{
                size: A4;
                margin: 10mm;
            }}
            :root {{
                --bg: #ffffff;
                --card: #ffffff;
                --subtle: #f3f4f6;
                --border: #e5e7eb;
                --border-strong: #cdd3dc;
                --text: #111827;
                --text-secondary: #374151;
                --text-muted: #6b7280;
                --accent: #1d4ed8;
                --green: #15803d;
                --red: #b91c1c;
                --amber: #b45309;
            }}
            body {{
                background: #ffffff;
                padding: 0;
                font-size: 10pt;
            }}
            .summary, .card {{
                break-inside: avoid;
            }}
            tbody tr:hover td {{
                background: transparent;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <div class="header-top">
                <div>
                    <div class="header-title">{title}</div>
                    <div class="header-sub">{strategy_name} on {symbol}, {start_date} to {end_date}</div>
                </div>
                <div class="header-gen">
                    Generated {run_ts}<br>Executive summary
                </div>
            </div>
            <dl class="meta">
                <div><dt>Strategy</dt><dd>{strategy_name}</dd></div>
                <div><dt>Instrument</dt><dd>{symbol}</dd></div>
                <div><dt>Period</dt><dd>{start_date} to {end_date}</dd></div>
                <div><dt>Sessions</dt><dd>{n}</dd></div>
                <div><dt>Initial capital</dt><dd>Rs {format_inr(init_equity, 0)}</dd></div>
                <div><dt>Risk-free rate</dt><dd>{risk_free_rate*100:.2f}%</dd></div>
            </dl>
        </header>

        <section class="summary">
            <div class="hero">
                <div class="hero-label">Ending equity</div>
                <div class="hero-value">Rs {format_inr(final_equity, 2)}</div>
                <div class="hero-pnl" style="color: {pnl_color};">{pnl_sign}Rs {format_inr(total_pnl, 2)} ({tot_ret_pct:+.2f}%)</div>
                <div class="hero-sub">On Rs {format_inr(init_equity, 0)} starting capital</div>
            </div>
            <div class="kpi-grid">
                <div class="kpi">
                    <div class="kpi-label">CAGR</div>
                    <div class="kpi-val" style="color: {pnl_color};">{cagr:+.2f}%</div>
                    <div class="kpi-sub">Annualized growth</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Sharpe ratio</div>
                    <div class="kpi-val">{sharpe:.2f}</div>
                    <div class="kpi-sub">Rf {risk_free_rate*100:.1f}%</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Sortino ratio</div>
                    <div class="kpi-val">{sortino:.2f}</div>
                    <div class="kpi-sub">Downside risk only</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Calmar ratio</div>
                    <div class="kpi-val">{calmar:.2f}</div>
                    <div class="kpi-sub">CAGR / max drawdown</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Max drawdown</div>
                    <div class="kpi-val" style="color: var(--red);">{max_dd:.2f}%</div>
                    <div class="kpi-sub">Peak to trough</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Win rate</div>
                    <div class="kpi-val">{win_rate:.1f}%</div>
                    <div class="kpi-sub">{tr.get('winning_trades', 0)} wins / {tr.get('losing_trades', 0)} losses</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Profit factor</div>
                    <div class="kpi-val">{profit_factor:.2f}</div>
                    <div class="kpi-sub">Gross win / gross loss</div>
                </div>
                <div class="kpi">
                    <div class="kpi-label">Closed trades</div>
                    <div class="kpi-val">{total_trades}</div>
                    <div class="kpi-sub">Completed roundtrips</div>
                </div>
            </div>
        </section>

        <section class="card">
            <div class="card-head">
                <div class="card-title">Portfolio equity</div>
                <div class="legend">
                    <span><i></i>Equity</span>
                    <span><i class="hwm"></i>High-water mark</span>
                    <span><i class="base"></i>Starting capital</span>
                </div>
            </div>
            {svg_chart}
            <div class="chart-sep">
                <div class="chart-sep-label">Drawdown from peak</div>
                {svg_dd}
            </div>
        </section>

        <section class="card">
            <div class="card-head">
                <div class="card-title">Recent trades (last 10)</div>
            </div>
            <div class="table-scroll">
                <table>
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Entry date</th>
                            <th>Exit date</th>
                            <th class="center">Side</th>
                            <th class="right">Entry price</th>
                            <th class="right">Exit price</th>
                            <th class="right">Net P&amp;L</th>
                            <th class="right">Return</th>
                        </tr>
                    </thead>
                    <tbody>
                        {trade_rows}
                    </tbody>
                </table>
            </div>
        </section>

        <div class="footer">
            Returns are mark-to-market on daily equity, annualized over 252 sessions. All amounts in INR (Rs).
        </div>
    </div>
</body>
</html>
"""
        return html


MinimalTheme = SimpleTheme