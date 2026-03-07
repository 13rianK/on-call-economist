#!/usr/bin/env python3
"""
FRED Chart Generator
====================
Creates publication-quality charts from FRED data fetched by fred_fetch.py.

Usage:
    python fred_chart.py --data data.json --series UNRATE --title "Unemployment Rate" --output chart.png
    python fred_chart.py --data data.json --series DGS2 DGS10 DGS30 --chart-type multi --title "Treasury Yields" --output yields.png
    python fred_chart.py --data data.json --chart-type yield-curve --title "Yield Curve" --output yc.png
    python fred_chart.py --data data.json --series GDP --chart-type bar --title "GDP" --output gdp.png

Dependencies: matplotlib, pandas (install with: pip install matplotlib pandas --break-system-packages)
"""

import argparse
import json
import os
import sys
from datetime import datetime

try:
    import matplotlib
    matplotlib.use("Agg")  # Non-interactive backend
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import matplotlib.ticker as mticker
except ImportError:
    print("Installing matplotlib...", file=sys.stderr)
    os.system(f"{sys.executable} -m pip install matplotlib --break-system-packages -q")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import matplotlib.ticker as mticker

try:
    import pandas as pd
except ImportError:
    print("Installing pandas...", file=sys.stderr)
    os.system(f"{sys.executable} -m pip install pandas --break-system-packages -q")
    import pandas as pd

# ── Chart Style ──────────────────────────────────────────────────────────────

COLORS = [
    "#1f77b4",  # Blue
    "#d62728",  # Red
    "#2ca02c",  # Green
    "#ff7f0e",  # Orange
    "#9467bd",  # Purple
    "#8c564b",  # Brown
    "#e377c2",  # Pink
    "#7f7f7f",  # Gray
]

STYLE_DEFAULTS = {
    "figure.figsize": (12, 6),
    "figure.dpi": 150,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 12,
    "legend.fontsize": 10,
    "lines.linewidth": 2,
}


def apply_style():
    plt.rcParams.update(STYLE_DEFAULTS)


def load_data(data_path):
    """Load JSON data from fred_fetch.py output."""
    with open(data_path) as f:
        return json.load(f)


def series_to_dataframe(series_data):
    """Convert a single series dict to a pandas DataFrame."""
    obs = series_data.get("observations", [])
    df = pd.DataFrame(obs)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"])
    df = df.set_index("date")
    return df


def add_recession_shading(ax, start_date, end_date):
    """Add NBER recession shading bars. Uses a hardcoded list of recent recessions."""
    recessions = [
        ("2001-03-01", "2001-11-01"),
        ("2007-12-01", "2009-06-01"),
        ("2020-02-01", "2020-04-01"),
    ]
    for rec_start, rec_end in recessions:
        rs = pd.Timestamp(rec_start)
        re = pd.Timestamp(rec_end)
        if rs <= end_date and re >= start_date:
            ax.axvspan(max(rs, start_date), min(re, end_date), alpha=0.15, color="gray", label=None)


def format_date_axis(ax, date_range_days):
    """Auto-format x-axis dates based on the time span."""
    if date_range_days > 3650:  # 10+ years
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    elif date_range_days > 1825:  # 5-10 years
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    elif date_range_days > 365:  # 1-5 years
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    else:  # < 1 year
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")


def chart_single(data, series_id, title, output, recession_bars=True):
    """Single series line chart."""
    apply_style()
    sdata = data["series"][series_id]
    df = series_to_dataframe(sdata)
    if df.empty:
        print(f"No data for {series_id}", file=sys.stderr)
        return

    fig, ax = plt.subplots()
    ax.plot(df.index, df["value"], color=COLORS[0], linewidth=2)

    if recession_bars:
        add_recession_shading(ax, df.index.min(), df.index.max())

    # Annotate latest value
    latest_date = df.index[-1]
    latest_val = df["value"].iloc[-1]
    ax.annotate(
        f"{latest_val:,.1f}",
        xy=(latest_date, latest_val),
        xytext=(10, 10),
        textcoords="offset points",
        fontsize=10,
        fontweight="bold",
        color=COLORS[0],
        arrowprops=dict(arrowstyle="->", color=COLORS[0], lw=1),
    )

    units = sdata.get("units", "")
    ax.set_title(title or sdata.get("title", series_id), fontweight="bold")
    ax.set_ylabel(units)

    date_range = (df.index.max() - df.index.min()).days
    format_date_axis(ax, date_range)

    ax.text(
        0.99, 0.01,
        f"Source: FRED ({series_id}) | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Chart saved: {output}")


def chart_multi(data, series_ids, title, output, recession_bars=True, normalize=False):
    """Multi-series overlay chart."""
    apply_style()
    fig, ax = plt.subplots()

    all_dates = []
    for i, sid in enumerate(series_ids):
        if sid not in data["series"]:
            print(f"Warning: {sid} not in data, skipping", file=sys.stderr)
            continue
        sdata = data["series"][sid]
        df = series_to_dataframe(sdata)
        if df.empty:
            continue

        values = df["value"]
        if normalize and len(values) > 0:
            values = (values / values.iloc[0]) * 100  # Normalize to 100 at start

        label = sdata.get("title", sid)
        if len(label) > 40:
            label = sid  # Use series ID if title too long
        ax.plot(df.index, values, color=COLORS[i % len(COLORS)], label=label, linewidth=2)
        all_dates.extend(df.index.tolist())

    if recession_bars and all_dates:
        add_recession_shading(ax, min(all_dates), max(all_dates))

    ax.set_title(title or "FRED Data Comparison", fontweight="bold")
    if normalize:
        ax.set_ylabel("Index (start = 100)")
    ax.legend(loc="best", framealpha=0.9)

    if all_dates:
        date_range = (max(all_dates) - min(all_dates)).days
        format_date_axis(ax, date_range)

    ax.text(
        0.99, 0.01,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Chart saved: {output}")


def chart_yield_curve(data, title, output):
    """Yield curve snapshot using Treasury series."""
    apply_style()
    maturities_map = {
        "DGS1MO": 1 / 12,
        "DGS3MO": 3 / 12,
        "DGS6MO": 6 / 12,
        "DGS1": 1,
        "DGS2": 2,
        "DGS5": 5,
        "DGS7": 7,
        "DGS10": 10,
        "DGS20": 20,
        "DGS30": 30,
    }
    labels_map = {
        "DGS1MO": "1M",
        "DGS3MO": "3M",
        "DGS6MO": "6M",
        "DGS1": "1Y",
        "DGS2": "2Y",
        "DGS5": "5Y",
        "DGS7": "7Y",
        "DGS10": "10Y",
        "DGS20": "20Y",
        "DGS30": "30Y",
    }

    points = []
    for sid, maturity in maturities_map.items():
        if sid in data["series"]:
            df = series_to_dataframe(data["series"][sid])
            if not df.empty:
                latest = df["value"].iloc[-1]
                latest_date = df.index[-1]
                points.append((maturity, latest, labels_map.get(sid, sid), latest_date))

    if not points:
        print("No yield curve data found", file=sys.stderr)
        return

    points.sort(key=lambda x: x[0])
    mats, yields, labels, _ = zip(*points)

    fig, ax = plt.subplots()
    ax.plot(mats, yields, "o-", color=COLORS[0], linewidth=2.5, markersize=8)

    for m, y, label in zip(mats, yields, labels):
        ax.annotate(f"{y:.2f}%", (m, y), textcoords="offset points", xytext=(0, 12),
                     ha="center", fontsize=9, fontweight="bold")

    ax.set_xticks(list(mats))
    ax.set_xticklabels(labels)
    ax.set_xlabel("Maturity")
    ax.set_ylabel("Yield (%)")
    ax.set_title(title or f"U.S. Treasury Yield Curve ({points[0][3].strftime('%b %d, %Y')})",
                 fontweight="bold")

    # Check for inversion
    if len(yields) >= 2:
        short = yields[0]
        long = yields[-1]
        if short > long:
            ax.text(0.5, 0.95, "⚠ INVERTED", transform=ax.transAxes, fontsize=12,
                    color="red", ha="center", va="top", fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", edgecolor="red"))

    ax.text(
        0.99, 0.01,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Yield curve chart saved: {output}")


def chart_bar(data, series_id, title, output, last_n=20):
    """Bar chart (useful for quarterly/annual data like GDP growth)."""
    apply_style()
    sdata = data["series"][series_id]
    df = series_to_dataframe(sdata)
    if df.empty:
        print(f"No data for {series_id}", file=sys.stderr)
        return

    df = df.tail(last_n)
    fig, ax = plt.subplots()

    colors = [COLORS[0] if v >= 0 else COLORS[1] for v in df["value"]]
    ax.bar(df.index, df["value"], width=60, color=colors, alpha=0.8)

    ax.axhline(y=0, color="black", linewidth=0.8)
    units = sdata.get("units", "")
    ax.set_title(title or sdata.get("title", series_id), fontweight="bold")
    ax.set_ylabel(units)

    date_range = (df.index.max() - df.index.min()).days
    format_date_axis(ax, date_range)

    ax.text(
        0.99, 0.01,
        f"Source: FRED ({series_id}) | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Bar chart saved: {output}")


def chart_heatmap(data, series_ids, title, output, window=12):
    """
    Correlation heatmap: rolling N-month Pearson correlation matrix across series.

    Unlike ts_analysis.py (which does deeper rolling analysis), this is a quick
    visual snapshot using the most recent `window` observations per series.
    Useful for: "Are inflation and unemployment moving together or apart?"
    """
    apply_style()

    frames = {}
    for sid in series_ids:
        if sid not in data.get("series", {}):
            print(f"Warning: {sid} not in data, skipping", file=sys.stderr)
            continue
        obs = data["series"][sid].get("observations", [])
        df = pd.DataFrame(obs)
        if df.empty:
            continue
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df = df.dropna(subset=["value"]).set_index("date")["value"]
        frames[sid] = df

    if len(frames) < 2:
        print("Need at least 2 series for heatmap", file=sys.stderr)
        return

    combined = pd.DataFrame(frames).dropna()
    recent = combined.tail(window)
    corr = recent.corr().round(3)

    n = len(corr)
    fig, ax = plt.subplots(figsize=(max(6, n * 1.6), max(5, n * 1.4)))

    try:
        import numpy as np
        data_arr = corr.values
    except ImportError:
        data_arr = [[corr.iloc[i, j] for j in range(n)] for i in range(n)]
        import numpy as np
        data_arr = np.array(data_arr)

    im = ax.imshow(data_arr, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    plt.colorbar(im, ax=ax, shrink=0.8, label="Pearson r")

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right")
    ax.set_yticklabels(corr.index)

    for i in range(n):
        for j in range(n):
            val = data_arr[i, j]
            color = "white" if abs(val) > 0.6 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=10, fontweight="bold", color=color)

    latest_date = combined.index[-1].strftime("%b %Y")
    ax.set_title(
        title or f"Correlation Matrix — Last {window} Months (as of {latest_date})",
        fontweight="bold", pad=12
    )
    ax.text(
        0.99, -0.18,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray", ha="right",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Correlation heatmap saved: {output}")


def chart_scatter(data, series_x, series_y, title, output, last_n=60, add_regression=True):
    """
    Scatter plot of two series with optional regression line.

    Useful for visualizing:
    - Phillips Curve: unemployment (UNRATE) vs. inflation (CPILFESL)
    - Okun's Law: GDP growth vs. unemployment change
    - Beveridge Curve: job openings vs. unemployment
    """
    apply_style()

    def get_series(sid):
        if sid not in data.get("series", {}):
            return pd.Series(dtype=float)
        obs = data["series"][sid].get("observations", [])
        df = pd.DataFrame(obs)
        if df.empty:
            return pd.Series(dtype=float)
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df = df.dropna(subset=["value"]).set_index("date")["value"]
        return df

    sx = get_series(series_x)
    sy = get_series(series_y)

    if sx.empty or sy.empty:
        print(f"Missing data for scatter chart", file=sys.stderr)
        return

    combined = pd.DataFrame({"x": sx, "y": sy}).dropna().tail(last_n)
    if combined.empty:
        print("No overlapping data for scatter chart", file=sys.stderr)
        return

    fig, ax = plt.subplots()

    # Color points by time (recent = darker)
    n = len(combined)
    colors_time = plt.cm.Blues([(i / n * 0.7 + 0.3) for i in range(n)])
    ax.scatter(combined["x"], combined["y"], c=colors_time, s=40, zorder=3, alpha=0.8)

    # Mark first and last points
    ax.scatter(combined["x"].iloc[0], combined["y"].iloc[0],
               color="gray", s=80, zorder=4, label=f"Start: {combined.index[0].strftime('%b %Y')}")
    ax.scatter(combined["x"].iloc[-1], combined["y"].iloc[-1],
               color=COLORS[1], s=120, zorder=5, marker="*",
               label=f"Latest: {combined.index[-1].strftime('%b %Y')}")

    # Regression line
    if add_regression:
        try:
            import numpy as np
            m, b = np.polyfit(combined["x"], combined["y"], 1)
            x_range = [combined["x"].min(), combined["x"].max()]
            y_range = [m * x + b for x in x_range]
            ax.plot(x_range, y_range, color=COLORS[1], linewidth=1.5,
                    linestyle="--", alpha=0.7, label=f"Trend (slope: {m:.2f})")
        except Exception:
            pass

    x_title = data["series"].get(series_x, {}).get("title", series_x)
    y_title = data["series"].get(series_y, {}).get("title", series_y)

    if len(x_title) > 35:
        x_title = series_x
    if len(y_title) > 35:
        y_title = series_y

    ax.set_xlabel(x_title)
    ax.set_ylabel(y_title)
    ax.set_title(title or f"{series_x} vs. {series_y} (Last {n} observations)", fontweight="bold")
    ax.legend(loc="best", framealpha=0.9, fontsize=9)

    ax.text(
        0.99, 0.01,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Scatter chart saved: {output}")


def chart_dual(data, series_left, series_right, title, output, recession_bars=True):
    """
    Dual y-axis chart for two series with different scales.

    Useful for: unemployment vs. inflation, GDP growth vs. rates, payrolls vs. wages.
    Left axis = series_left (blue), Right axis = series_right (red).
    """
    apply_style()

    def get_df(sid):
        if sid not in data.get("series", {}):
            return pd.DataFrame()
        obs = data["series"][sid].get("observations", [])
        df = pd.DataFrame(obs)
        if df.empty:
            return df
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df = df.dropna(subset=["value"]).set_index("date")
        return df

    df_l = get_df(series_left)
    df_r = get_df(series_right)

    if df_l.empty or df_r.empty:
        print("Missing data for dual-axis chart", file=sys.stderr)
        return

    fig, ax1 = plt.subplots()
    ax2 = ax1.twinx()

    ax1.plot(df_l.index, df_l["value"], color=COLORS[0], linewidth=2, label=series_left)
    ax2.plot(df_r.index, df_r["value"], color=COLORS[1], linewidth=2,
             linestyle="--", label=series_right)

    if recession_bars:
        all_dates = pd.concat([df_l.index.to_series(), df_r.index.to_series()])
        add_recession_shading(ax1, all_dates.min(), all_dates.max())

    # Labels
    l_units = data["series"].get(series_left, {}).get("units", "")
    r_units = data["series"].get(series_right, {}).get("units", "")
    l_title_short = data["series"].get(series_left, {}).get("title", series_left)
    r_title_short = data["series"].get(series_right, {}).get("title", series_right)

    if len(l_title_short) > 30:
        l_title_short = series_left
    if len(r_title_short) > 30:
        r_title_short = series_right

    ax1.set_ylabel(f"{l_title_short}\n({l_units})" if l_units else l_title_short, color=COLORS[0])
    ax2.set_ylabel(f"{r_title_short}\n({r_units})" if r_units else r_title_short, color=COLORS[1])
    ax1.tick_params(axis="y", colors=COLORS[0])
    ax2.tick_params(axis="y", colors=COLORS[1])

    ax1.set_title(title or f"{series_left} (left) vs. {series_right} (right)", fontweight="bold")

    # Combined legend
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="best", framealpha=0.9, fontsize=9)

    all_dates_combined = pd.concat([df_l.index.to_series(), df_r.index.to_series()])
    date_range = (all_dates_combined.max() - all_dates_combined.min()).days
    format_date_axis(ax1, date_range)

    ax1.text(
        0.99, 0.01,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax1.transAxes, fontsize=8, color="gray",
        ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)
    print(f"Dual-axis chart saved: {output}")


def main():
    parser = argparse.ArgumentParser(description="Generate charts from FRED data")
    parser.add_argument("--data", required=True, help="Path to JSON data from fred_fetch.py")
    parser.add_argument("--series", nargs="+", help="Series ID(s) to chart")
    parser.add_argument("--chart-type",
                        choices=["single", "multi", "yield-curve", "bar",
                                 "heatmap", "scatter", "dual"],
                        default="single", help="Chart type")
    parser.add_argument("--title", help="Chart title")
    parser.add_argument("--output", required=True, help="Output image path (.png)")
    parser.add_argument("--no-recession-bars", action="store_true", help="Disable recession shading")
    parser.add_argument("--normalize", action="store_true",
                        help="Normalize multi-series to 100 at start (for comparing different scales)")
    parser.add_argument("--last-n", type=int, default=20, help="For bar charts: show last N observations")
    parser.add_argument("--window", type=int, default=12,
                        help="For heatmap: rolling window in months (default: 12)")

    args = parser.parse_args()
    data = load_data(args.data)
    recession_bars = not args.no_recession_bars

    if args.chart_type == "yield-curve":
        chart_yield_curve(data, args.title, args.output)
    elif args.chart_type == "bar":
        if not args.series or len(args.series) != 1:
            parser.error("Bar chart requires exactly one --series")
        chart_bar(data, args.series[0], args.title, args.output, args.last_n)
    elif args.chart_type == "heatmap":
        if not args.series or len(args.series) < 2:
            parser.error("Heatmap requires at least 2 --series")
        chart_heatmap(data, args.series, args.title, args.output, window=args.window)
    elif args.chart_type == "scatter":
        if not args.series or len(args.series) != 2:
            parser.error("Scatter chart requires exactly 2 --series (x then y)")
        chart_scatter(data, args.series[0], args.series[1], args.title, args.output,
                      last_n=args.last_n)
    elif args.chart_type == "dual":
        if not args.series or len(args.series) != 2:
            parser.error("Dual-axis chart requires exactly 2 --series (left then right)")
        chart_dual(data, args.series[0], args.series[1], args.title, args.output, recession_bars)
    elif args.chart_type == "multi" or (args.series and len(args.series) > 1):
        chart_multi(data, args.series, args.title, args.output, recession_bars, args.normalize)
    else:
        if not args.series:
            parser.error("Provide --series for single/multi charts")
        chart_single(data, args.series[0], args.title, args.output, recession_bars)


if __name__ == "__main__":
    main()
