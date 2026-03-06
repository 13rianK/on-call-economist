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


def main():
    parser = argparse.ArgumentParser(description="Generate charts from FRED data")
    parser.add_argument("--data", required=True, help="Path to JSON data from fred_fetch.py")
    parser.add_argument("--series", nargs="+", help="Series ID(s) to chart")
    parser.add_argument("--chart-type", choices=["single", "multi", "yield-curve", "bar"],
                        default="single", help="Chart type")
    parser.add_argument("--title", help="Chart title")
    parser.add_argument("--output", required=True, help="Output image path (.png)")
    parser.add_argument("--no-recession-bars", action="store_true", help="Disable recession shading")
    parser.add_argument("--normalize", action="store_true",
                        help="Normalize multi-series to 100 at start (for comparing different scales)")
    parser.add_argument("--last-n", type=int, default=20, help="For bar charts: show last N observations")

    args = parser.parse_args()
    data = load_data(args.data)
    recession_bars = not args.no_recession_bars

    if args.chart_type == "yield-curve":
        chart_yield_curve(data, args.title, args.output)
    elif args.chart_type == "bar":
        if not args.series or len(args.series) != 1:
            parser.error("Bar chart requires exactly one --series")
        chart_bar(data, args.series[0], args.title, args.output, args.last_n)
    elif args.chart_type == "multi" or (args.series and len(args.series) > 1):
        chart_multi(data, args.series, args.title, args.output, recession_bars, args.normalize)
    else:
        if not args.series:
            parser.error("Provide --series for single/multi charts")
        chart_single(data, args.series[0], args.title, args.output, recession_bars)


if __name__ == "__main__":
    main()
