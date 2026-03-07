#!/usr/bin/env python3
"""
intl_macro.py — International Macro Comparison for On-Call Economist

Pulls comparable macro data for G7 + select EM economies via FRED international series.
Enables side-by-side comparison of:
  - Policy rates (central bank rates)
  - Inflation (CPI YoY)
  - Real GDP growth
  - Unemployment rates
  - 10Y government bond yields (where available)
  - Exchange rates vs USD

Useful for questions like:
  "Is the Fed more hawkish than the ECB right now?"
  "How does US inflation compare to Europe and Japan?"
  "Which G7 central bank has the most room to cut?"
  "How is emerging market stress affecting currencies?"

Usage:
  python intl_macro.py --api-key $FRED_API_KEY --output /tmp/intl.json
  python intl_macro.py --api-key $FRED_API_KEY --chart /tmp/intl_dashboard.png
  python intl_macro.py --api-key $FRED_API_KEY --compare rates --chart /tmp/rates.png
  python intl_macro.py --data /tmp/intl.json --compare inflation
"""

import argparse
import json
import os
import sys
from datetime import datetime

# ── auto-install dependencies ──────────────────────────────────────────────────
def _ensure(packages):
    import importlib
    import subprocess
    for pkg, imp in packages:
        try:
            importlib.import_module(imp)
        except ImportError:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", pkg, "--break-system-packages", "-q"]
            )

_ensure([
    ("pandas", "pandas"),
    ("numpy", "numpy"),
    ("matplotlib", "matplotlib"),
    ("requests", "requests"),
])

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import warnings
warnings.filterwarnings("ignore")


# ─────────────────────────────────────────────────────────────────────────────
# COUNTRY / SERIES CATALOG
# Maps country → category → FRED series ID
# All series verified available in FRED as of 2024
# ─────────────────────────────────────────────────────────────────────────────

COUNTRY_META = {
    "US": {
        "label": "United States",
        "flag": "🇺🇸",
        "color": "#4a90d9",
        "region": "G7",
        "central_bank": "Federal Reserve",
    },
    "EA": {
        "label": "Euro Area",
        "flag": "🇪🇺",
        "color": "#2980b9",
        "region": "G7",
        "central_bank": "ECB",
    },
    "DE": {
        "label": "Germany",
        "flag": "🇩🇪",
        "color": "#27ae60",
        "region": "G7",
        "central_bank": "ECB (DE)",
    },
    "GB": {
        "label": "United Kingdom",
        "flag": "🇬🇧",
        "color": "#e74c3c",
        "region": "G7",
        "central_bank": "Bank of England",
    },
    "JP": {
        "label": "Japan",
        "flag": "🇯🇵",
        "color": "#e67e22",
        "region": "G7",
        "central_bank": "Bank of Japan",
    },
    "CA": {
        "label": "Canada",
        "flag": "🇨🇦",
        "color": "#c0392b",
        "region": "G7",
        "central_bank": "Bank of Canada",
    },
    "AU": {
        "label": "Australia",
        "flag": "🇦🇺",
        "color": "#8e44ad",
        "region": "Other DM",
        "central_bank": "RBA",
    },
    "CN": {
        "label": "China",
        "flag": "🇨🇳",
        "color": "#c0392b",
        "region": "EM",
        "central_bank": "PBOC",
    },
    "BR": {
        "label": "Brazil",
        "flag": "🇧🇷",
        "color": "#16a085",
        "region": "EM",
        "central_bank": "BCB",
    },
    "MX": {
        "label": "Mexico",
        "flag": "🇲🇽",
        "color": "#f39c12",
        "region": "EM",
        "central_bank": "Banxico",
    },
}

# FRED series IDs by country and category
# Format: {country_code: {category: series_id}}
SERIES_CATALOG = {
    "US": {
        "policy_rate": "FEDFUNDS",
        "inflation_cpi": "CPIAUCSL",
        "inflation_core": "CPILFESL",
        "unemployment": "UNRATE",
        "gdp_growth": "GDPC1",
        "bond_yield_10y": "DGS10",
        "exchange_rate": None,  # USD is the base
    },
    "EA": {
        "policy_rate": "ECBDFR",         # ECB Deposit Facility Rate
        "inflation_cpi": "CP0000EZ19M086NEST",  # EA HICP
        "inflation_core": "CPGRLE01EZM659N",     # EA core CPI (less food & energy)
        "unemployment": "LRHUTTTTEZM156S",       # EA unemployment rate
        "gdp_growth": "CLVMNACSCAB1GQEA19",      # EA real GDP
        "bond_yield_10y": None,
        "exchange_rate": "DEXUSEU",       # EUR/USD
    },
    "DE": {
        "policy_rate": None,              # uses ECB
        "inflation_cpi": "DEUCPIALLMINMEI",      # Germany CPI
        "inflation_core": "CPGRLE01DEM659N",     # Germany core
        "unemployment": "LRHUTTTTDEM156S",
        "gdp_growth": "CLVMNACSCAB1GQDE",
        "bond_yield_10y": "IRLTLT01DEM156N",     # Germany 10Y Bund
        "exchange_rate": None,            # EUR
    },
    "GB": {
        "policy_rate": "BOEBR",          # Bank of England Bank Rate
        "inflation_cpi": "GBRCPIALLMINMEI",
        "inflation_core": "CPGRLE01GBM659N",
        "unemployment": "LRHUTTTTGBM156S",
        "gdp_growth": "CLVMNACSCAB1GQGB",
        "bond_yield_10y": "IRLTLT01GBM156N",
        "exchange_rate": "DEXUSUK",       # GBP/USD
    },
    "JP": {
        "policy_rate": "IRSTCB01JPM156N",  # Japan policy rate (call rate)
        "inflation_cpi": "JPNCPIALLMINMEI",
        "inflation_core": "CPGRLE01JPM659N",
        "unemployment": "LRHUTTTTJPM156S",
        "gdp_growth": "CLVMNACSCAB1GQJP",
        "bond_yield_10y": "IRLTLT01JPM156N",
        "exchange_rate": "DEXJPUS",       # JPY/USD (JPY per 1 USD, inverted)
    },
    "CA": {
        "policy_rate": "IRSTCB01CAM156N",
        "inflation_cpi": "CANCPIALLMINMEI",
        "inflation_core": "CPGRLE01CAM659N",
        "unemployment": "LRHUTTTTCAM156S",
        "gdp_growth": "CLVMNACSCAB1GQCA",
        "bond_yield_10y": "IRLTLT01CAM156N",
        "exchange_rate": "DEXCAUS",       # CAD/USD
    },
    "AU": {
        "policy_rate": "IRSTCB01AUM156N",
        "inflation_cpi": "AUSCPIALLMINMEI",
        "inflation_core": None,
        "unemployment": "LRHUTTTTAUM156S",
        "gdp_growth": "CLVMNACSCAB1GQAU",
        "bond_yield_10y": "IRLTLT01AUM156N",
        "exchange_rate": "DEXUSAL",       # AUD/USD
    },
    "CN": {
        "policy_rate": "IRSTCB01CNM156N",
        "inflation_cpi": "CHNCPIALLMINMEI",
        "inflation_core": None,
        "unemployment": None,
        "gdp_growth": "CHNGDPNQDSMEI",
        "bond_yield_10y": None,
        "exchange_rate": "DEXCHUS",       # CNY/USD
    },
    "BR": {
        "policy_rate": "IRSTCB01BRM156N",
        "inflation_cpi": "BRZCPIALLMINMEI",
        "inflation_core": None,
        "unemployment": "LRHUTTTTBRM156S",
        "gdp_growth": None,
        "bond_yield_10y": None,
        "exchange_rate": "DEXBZUS",       # BRL/USD
    },
    "MX": {
        "policy_rate": "IRSTCB01MXM156N",
        "inflation_cpi": "MEXCPIALLMINMEI",
        "inflation_core": None,
        "unemployment": "LRHUTTTTMXM156S",
        "gdp_growth": None,
        "bond_yield_10y": None,
        "exchange_rate": "DEXMXUS",       # MXN/USD
    },
}

# Default comparison groupings
COMPARISON_GROUPS = {
    "g7_rates":     ["US", "EA", "GB", "JP", "CA"],
    "g7_inflation": ["US", "EA", "DE", "GB", "JP", "CA"],
    "g7_full":      ["US", "EA", "GB", "JP", "CA"],
    "em_spotlight": ["US", "CN", "BR", "MX"],
    "all":          list(COUNTRY_META.keys()),
}


# ─────────────────────────────────────────────────────────────────────────────
# FRED DATA FETCHER
# ─────────────────────────────────────────────────────────────────────────────

def fetch_series(series_id: str, api_key: str, start_date: str = "2015-01-01",
                 quiet: bool = False) -> pd.Series | None:
    """Fetch a single FRED series. Returns None on failure."""
    import requests
    try:
        resp = requests.get(
            "https://api.stlouisfed.org/fred/series/observations",
            params={
                "series_id": series_id,
                "api_key": api_key,
                "observation_start": start_date,
                "file_type": "json",
            },
            timeout=15,
        )
        resp.raise_for_status()
        obs = resp.json().get("observations", [])
        records = []
        for ob in obs:
            try:
                records.append((pd.to_datetime(ob["date"]), float(ob["value"])))
            except (ValueError, TypeError):
                continue
        if records:
            idx, vals = zip(*records)
            return pd.Series(vals, index=pd.DatetimeIndex(idx)).sort_index()
    except Exception as e:
        if not quiet:
            print(f"  Warning: {series_id}: {e}", file=sys.stderr)
    return None


def fetch_all_intl(api_key: str, countries: list[str] = None,
                   categories: list[str] = None,
                   start_date: str = "2015-01-01",
                   quiet: bool = False) -> dict:
    """
    Fetch all international series for the given countries and categories.
    Returns nested dict: {country_code: {category: pd.Series}}
    """
    if countries is None:
        countries = list(SERIES_CATALOG.keys())
    if categories is None:
        categories = ["policy_rate", "inflation_cpi", "unemployment",
                      "gdp_growth", "bond_yield_10y", "exchange_rate"]

    data = {}
    for cc in countries:
        if cc not in SERIES_CATALOG:
            continue
        data[cc] = {}
        country_catalog = SERIES_CATALOG[cc]
        for cat in categories:
            series_id = country_catalog.get(cat)
            if series_id is None:
                data[cc][cat] = None
                continue
            if not quiet:
                print(f"  {cc} {cat}: {series_id}", file=sys.stderr)
            s = fetch_series(series_id, api_key, start_date, quiet)
            data[cc][cat] = s
    return data


def load_intl_data(data_path: str) -> dict:
    """
    Load pre-fetched data from JSON (produced by --output).
    Returns nested dict: {country_code: {category: pd.Series}}
    """
    with open(data_path) as f:
        raw = json.load(f)
    data = {}
    for cc, cats in raw.items():
        data[cc] = {}
        for cat, obs_list in cats.items():
            if obs_list is None:
                data[cc][cat] = None
                continue
            records = []
            for ob in obs_list:
                try:
                    records.append((pd.to_datetime(ob["date"]), float(ob["value"])))
                except (ValueError, TypeError):
                    continue
            if records:
                idx, vals = zip(*records)
                data[cc][cat] = pd.Series(vals, index=pd.DatetimeIndex(idx)).sort_index()
            else:
                data[cc][cat] = None
    return data


def serialize_intl_data(data: dict) -> dict:
    """Convert pd.Series data to JSON-serializable format."""
    out = {}
    for cc, cats in data.items():
        out[cc] = {}
        for cat, series in cats.items():
            if series is None:
                out[cc][cat] = None
            else:
                out[cc][cat] = [
                    {"date": str(idx.date()), "value": float(v)}
                    for idx, v in series.items()
                    if not np.isnan(v)
                ]
    return out


# ─────────────────────────────────────────────────────────────────────────────
# ANALYSIS HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def get_latest(series: pd.Series | None, n_back: int = 0) -> float | None:
    """Get the latest (or n_back previous) non-NaN value."""
    if series is None or series.empty:
        return None
    valid = series.dropna()
    if len(valid) <= n_back:
        return None
    return float(valid.iloc[-(1 + n_back)])


def get_yoy(series: pd.Series | None) -> float | None:
    """
    Compute YoY % change of the latest observation.
    Works for level series (CPI, GDP) by computing pct change vs ~12 months ago.
    """
    if series is None or len(series) < 13:
        return None
    valid = series.dropna()
    if len(valid) < 13:
        return None
    latest = valid.iloc[-1]
    year_ago = valid.iloc[-13]
    if year_ago == 0:
        return None
    return ((latest - year_ago) / abs(year_ago)) * 100


def get_change_3m(series: pd.Series | None) -> float | None:
    """3-month change in level."""
    if series is None or len(series) < 4:
        return None
    valid = series.dropna()
    if len(valid) < 4:
        return None
    return float(valid.iloc[-1] - valid.iloc[-4])


def build_snapshot_table(data: dict, countries: list[str]) -> list[dict]:
    """
    Build a snapshot table of latest values for each country.
    Returns list of row dicts for easy display/export.
    """
    rows = []
    for cc in countries:
        if cc not in data:
            continue
        meta = COUNTRY_META.get(cc, {"label": cc, "flag": "", "region": "?"})
        cats = data[cc]

        # Policy rate: level
        rate = get_latest(cats.get("policy_rate"))
        rate_3m = get_change_3m(cats.get("policy_rate"))

        # CPI: YoY%
        cpi_series = cats.get("inflation_cpi")
        if cpi_series is not None and len(cpi_series) > 1:
            latest_cpi = get_latest(cpi_series)
            prev_cpi = get_latest(cpi_series, n_back=1)
            if latest_cpi is not None and prev_cpi is not None:
                # If series already shows YoY (values > 0 and < 20), use directly
                if 0 < latest_cpi < 25:
                    cpi_yoy = latest_cpi  # Series is already YoY %
                else:
                    cpi_yoy = get_yoy(cpi_series)  # Compute from level
            else:
                cpi_yoy = None
        else:
            cpi_yoy = None

        # Unemployment
        unemp = get_latest(cats.get("unemployment"))

        # Bond yield 10Y
        bond10y = get_latest(cats.get("bond_yield_10y"))

        # Exchange rate vs USD (latest)
        fx = get_latest(cats.get("exchange_rate"))
        fx_3m = get_change_3m(cats.get("exchange_rate"))

        rows.append({
            "country_code": cc,
            "country": meta["label"],
            "flag": meta.get("flag", ""),
            "region": meta["region"],
            "central_bank": meta.get("central_bank", ""),
            "policy_rate": rate,
            "policy_rate_3m_change": rate_3m,
            "inflation_cpi_yoy": cpi_yoy,
            "unemployment_rate": unemp,
            "bond_yield_10y": bond10y,
            "fx_vs_usd": fx,
            "fx_3m_change": fx_3m,
        })
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# TEXT ANALYSIS OUTPUTS
# ─────────────────────────────────────────────────────────────────────────────

def analyze_policy_divergence(rows: list[dict]) -> str:
    """Describe policy rate divergence across countries."""
    valid = [(r["country"], r["policy_rate"]) for r in rows
             if r["policy_rate"] is not None]
    if not valid:
        return "No policy rate data available."
    valid.sort(key=lambda x: x[1], reverse=True)
    highest = valid[0]
    lowest = valid[-1]
    spread = highest[1] - lowest[1]
    lines = [
        f"Policy Rate Divergence:",
        f"  Highest: {highest[0]} at {highest[1]:.2f}%",
        f"  Lowest:  {lowest[0]} at {lowest[1]:.2f}%",
        f"  Spread:  {spread:.2f}pp",
    ]
    if spread > 4:
        lines.append("  ⚠ Large divergence — significant carry trade and FX pressure implications")
    elif spread > 2:
        lines.append("  ~ Moderate divergence — some policy cycle differentiation")
    else:
        lines.append("  ✓ Convergence — central banks broadly aligned")
    return "\n".join(lines)


def analyze_inflation_comparison(rows: list[dict]) -> str:
    """Describe inflation differences across countries."""
    valid = [(r["country"], r["inflation_cpi_yoy"]) for r in rows
             if r["inflation_cpi_yoy"] is not None]
    if not valid:
        return "No inflation data available."
    valid.sort(key=lambda x: x[1], reverse=True)
    lines = [
        "Inflation Comparison (CPI YoY %):",
    ]
    for country, val in valid:
        bar = "█" * min(int(val), 20)
        flag = "⚠" if val > 4.0 else ("✓" if val < 2.5 else "~")
        lines.append(f"  {flag} {country:<20} {val:>5.1f}%  {bar}")
    us_val = next((v for c, v in valid if c == "United States"), None)
    if us_val is not None:
        above = [c for c, v in valid if v > us_val and c != "United States"]
        below = [c for c, v in valid if v < us_val and c != "United States"]
        if above:
            lines.append(f"\n  US inflation higher than: {', '.join(below)}")
        if below:
            lines.append(f"  US inflation lower than:  {', '.join(above)}")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# CHARTING
# ─────────────────────────────────────────────────────────────────────────────

COUNTRY_COLORS = {cc: meta["color"] for cc, meta in COUNTRY_META.items()}


def chart_rates_comparison(data: dict, countries: list[str],
                            output_path: str, quiet: bool = False):
    """Time-series comparison of policy rates across countries."""
    fig, ax = plt.subplots(figsize=(14, 7))
    fig.patch.set_facecolor("#0f1117")
    ax.set_facecolor("#1a1d27")

    plotted = 0
    for cc in countries:
        if cc not in data:
            continue
        series = data[cc].get("policy_rate")
        if series is None or series.empty:
            continue
        meta = COUNTRY_META.get(cc, {})
        cutoff = series.index[-1] - pd.DateOffset(years=8)
        plot_data = series[series.index >= cutoff].dropna()
        ax.plot(plot_data.index, plot_data.values,
                label=f"{meta.get('flag','')} {meta.get('label', cc)} ({meta.get('central_bank','')})",
                color=COUNTRY_COLORS.get(cc, "#aaa"),
                linewidth=2.2, zorder=3)
        # Annotate latest value
        latest = plot_data.iloc[-1]
        ax.annotate(f"{latest:.2f}%",
                   xy=(plot_data.index[-1], latest),
                   xytext=(5, 0), textcoords="offset points",
                   color=COUNTRY_COLORS.get(cc, "#aaa"), fontsize=8, va="center")
        plotted += 1

    ax.set_title("Central Bank Policy Rates — International Comparison",
                color="white", fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel("Policy Rate (%)", color="white", fontsize=10)
    ax.legend(loc="upper left", framealpha=0.2, labelcolor="white", fontsize=8)
    ax.tick_params(colors="#888", labelsize=8)
    ax.grid(color="#333", linewidth=0.5, zorder=0)
    for spine in ax.spines.values():
        spine.set_edgecolor("#333")
    ax.yaxis.label.set_color("white")

    fig.text(0.5, 0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)
    plt.tight_layout(rect=[0, 0.02, 1, 1])
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


def chart_inflation_comparison(data: dict, countries: list[str],
                                output_path: str, quiet: bool = False):
    """Time-series comparison of inflation (CPI) across countries."""
    fig, ax = plt.subplots(figsize=(14, 7))
    fig.patch.set_facecolor("#0f1117")
    ax.set_facecolor("#1a1d27")

    for cc in countries:
        if cc not in data:
            continue
        series = data[cc].get("inflation_cpi")
        if series is None or series.empty:
            continue
        meta = COUNTRY_META.get(cc, {})
        cutoff = series.index[-1] - pd.DateOffset(years=8)
        plot_data = series[series.index >= cutoff].dropna()

        # Check if series is YoY % or level
        # If it looks like index values (>50), compute YoY
        recent_vals = plot_data.tail(24)
        if recent_vals.mean() > 20:
            # It's an index — compute YoY pct change
            plot_data = plot_data.pct_change(12) * 100
            plot_data = plot_data.dropna()

        ax.plot(plot_data.index, plot_data.values,
                label=f"{meta.get('flag','')} {meta.get('label', cc)}",
                color=COUNTRY_COLORS.get(cc, "#aaa"),
                linewidth=2.2, zorder=3)
        latest = plot_data.dropna().iloc[-1] if not plot_data.dropna().empty else None
        if latest is not None:
            ax.annotate(f"{latest:.1f}%",
                       xy=(plot_data.dropna().index[-1], latest),
                       xytext=(5, 0), textcoords="offset points",
                       color=COUNTRY_COLORS.get(cc, "#aaa"), fontsize=8, va="center")

    # 2% target line
    ax.axhline(y=2.0, color="#2ecc71", linewidth=1.0, linestyle="--",
               zorder=2, alpha=0.7, label="2% Target")

    ax.set_title("CPI Inflation (YoY %) — International Comparison",
                color="white", fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel("CPI YoY (%)", color="white", fontsize=10)
    ax.legend(loc="upper left", framealpha=0.2, labelcolor="white", fontsize=8)
    ax.tick_params(colors="#888", labelsize=8)
    ax.grid(color="#333", linewidth=0.5, zorder=0)
    for spine in ax.spines.values():
        spine.set_edgecolor("#333")

    fig.text(0.5, 0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)
    plt.tight_layout(rect=[0, 0.02, 1, 1])
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


def chart_dashboard(data: dict, countries: list[str],
                    output_path: str, quiet: bool = False):
    """
    Full international macro dashboard: 4-panel.
    Panels: policy rates | inflation | unemployment | bond yields
    """
    fig = plt.figure(figsize=(16, 12))
    fig.patch.set_facecolor("#0f1117")
    gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.4, wspace=0.35)

    panel_configs = [
        (gs[0, 0], "policy_rate", "Policy Rates (%)", False),
        (gs[0, 1], "inflation_cpi", "CPI Inflation (YoY %)", True),
        (gs[1, 0], "unemployment", "Unemployment Rate (%)", False),
        (gs[1, 1], "bond_yield_10y", "10Y Government Bond Yield (%)", False),
    ]

    for gs_pos, cat, title, compute_yoy in panel_configs:
        ax = fig.add_subplot(gs_pos)
        ax.set_facecolor("#1a1d27")
        plotted = 0
        for cc in countries:
            if cc not in data:
                continue
            series = data[cc].get(cat)
            if series is None or series.empty:
                continue
            meta = COUNTRY_META.get(cc, {})
            cutoff = series.index[-1] - pd.DateOffset(years=6)
            plot_data = series[series.index >= cutoff].dropna()

            if compute_yoy:
                # Detect if YoY computation needed
                if plot_data.mean() > 20:
                    plot_data = plot_data.pct_change(12) * 100
                    plot_data = plot_data.dropna()

            ax.plot(plot_data.index, plot_data.values,
                   label=f"{meta.get('flag','')} {meta.get('label', cc)}",
                   color=COUNTRY_COLORS.get(cc, "#aaa"),
                   linewidth=1.8, zorder=3)
            plotted += 1

        if cat == "inflation_cpi":
            ax.axhline(y=2.0, color="#2ecc71", linewidth=0.8,
                      linestyle="--", alpha=0.6, zorder=2)

        ax.set_title(title, color="white", fontsize=10, fontweight="bold")
        if plotted > 0:
            ax.legend(loc="best", framealpha=0.15, labelcolor="white", fontsize=7,
                     ncol=2 if plotted > 4 else 1)
        else:
            ax.text(0.5, 0.5, "No data", transform=ax.transAxes,
                   ha="center", va="center", color="#888")
        ax.tick_params(colors="#888", labelsize=7)
        ax.grid(color="#333", linewidth=0.4, zorder=0)
        for spine in ax.spines.values():
            spine.set_edgecolor("#333")

    # Main title
    group_labels = {cc: COUNTRY_META[cc]["label"] for cc in countries if cc in COUNTRY_META}
    regions = list(set(COUNTRY_META[cc]["region"] for cc in countries if cc in COUNTRY_META))
    fig.suptitle(
        f"International Macro Dashboard — {', '.join(sorted(regions))}",
        color="white", fontsize=14, fontweight="bold", y=0.98
    )
    fig.text(0.5, 0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)

    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


def chart_snapshot_bars(rows: list[dict], output_path: str, quiet: bool = False):
    """
    Bar chart snapshot of latest values across all countries for quick comparison.
    Shows: policy rate, inflation, unemployment side-by-side.
    """
    countries_with_data = [r for r in rows if r["policy_rate"] is not None
                           or r["inflation_cpi_yoy"] is not None]
    if not countries_with_data:
        return

    n = len(countries_with_data)
    fig, axes = plt.subplots(1, 3, figsize=(16, 6))
    fig.patch.set_facecolor("#0f1117")

    configs = [
        (axes[0], "policy_rate", "Policy Rate (%)"),
        (axes[1], "inflation_cpi_yoy", "CPI Inflation (YoY %)"),
        (axes[2], "unemployment_rate", "Unemployment Rate (%)"),
    ]

    for ax, field, title in configs:
        ax.set_facecolor("#1a1d27")
        labels = [f"{r['flag']} {r['country_code']}" for r in countries_with_data]
        values = [r[field] if r[field] is not None else 0 for r in countries_with_data]
        colors_bar = [COUNTRY_COLORS.get(r["country_code"], "#aaa")
                      for r in countries_with_data]

        bars = ax.bar(labels, values, color=colors_bar, zorder=2, width=0.6)
        for bar, val in zip(bars, values):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.05,
                       f"{val:.1f}", ha="center", va="bottom",
                       color="white", fontsize=8, fontweight="bold")

        if field == "inflation_cpi_yoy":
            ax.axhline(y=2.0, color="#2ecc71", linewidth=1.0, linestyle="--",
                      alpha=0.8, zorder=3, label="2% target")
            ax.legend(fontsize=8, framealpha=0.2, labelcolor="white")

        ax.set_title(title, color="white", fontsize=10, fontweight="bold")
        ax.tick_params(colors="#888", labelsize=8, axis="y")
        ax.tick_params(colors="white", labelsize=8, axis="x", rotation=30)
        ax.grid(axis="y", color="#333", linewidth=0.4, zorder=0)
        for spine in ax.spines.values():
            spine.set_edgecolor("#333")
        ax.set_ylim(bottom=0)

    fig.suptitle("International Macro Snapshot — Latest Values",
                color="white", fontsize=13, fontweight="bold")
    fig.text(0.5, 0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


# ─────────────────────────────────────────────────────────────────────────────
# FORMATTED PRINT
# ─────────────────────────────────────────────────────────────────────────────

def print_snapshot_table(rows: list[dict]):
    """Print a formatted snapshot table to stdout."""
    print(f"\n{'='*80}")
    print(f"INTERNATIONAL MACRO SNAPSHOT — {datetime.now().strftime('%Y-%m-%d')}")
    print(f"{'='*80}")
    header = f"{'':4} {'Country':<22} {'Rate%':>6} {'CPI%':>6} {'Unemp%':>7} {'10Y%':>6} {'FX/USD':>8}"
    print(header)
    print("─" * 80)
    for r in rows:
        rate = f"{r['policy_rate']:.2f}" if r['policy_rate'] is not None else "n/a"
        cpi  = f"{r['inflation_cpi_yoy']:.1f}" if r['inflation_cpi_yoy'] is not None else "n/a"
        unemp = f"{r['unemployment_rate']:.1f}" if r['unemployment_rate'] is not None else "n/a"
        bond = f"{r['bond_yield_10y']:.2f}" if r['bond_yield_10y'] is not None else "n/a"
        fx   = f"{r['fx_vs_usd']:.3f}" if r['fx_vs_usd'] is not None else "n/a"
        flag = r.get("flag", "  ")
        print(f"{flag:<4} {r['country']:<22} {rate:>6} {cpi:>6} {unemp:>7} {bond:>6} {fx:>8}")
    print()


# ─────────────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="International macro comparison across G7 and select EM economies"
    )
    data_group = parser.add_mutually_exclusive_group()
    data_group.add_argument("--data", help="Load pre-fetched data JSON")
    data_group.add_argument("--fetch", action="store_true",
                            help="Fetch fresh data from FRED (requires --api-key)")
    parser.add_argument("--api-key", default=os.environ.get("FRED_API_KEY"))
    parser.add_argument("--countries", nargs="+",
                        choices=list(COUNTRY_META.keys()),
                        help="Countries to include (default: G7)")
    parser.add_argument("--group",
                        choices=list(COMPARISON_GROUPS.keys()),
                        default="g7_rates",
                        help="Predefined country group (default: g7_rates)")
    parser.add_argument("--compare",
                        choices=["rates", "inflation", "dashboard", "snapshot"],
                        default="snapshot",
                        help="What to compare/chart (default: snapshot)")
    parser.add_argument("--start-date", default="2015-01-01")
    parser.add_argument("--output", help="Save data JSON to this path")
    parser.add_argument("--chart", help="Save chart PNG to this path")
    parser.add_argument("--quiet", action="store_true")

    args = parser.parse_args()

    # Determine countries
    countries = args.countries or COMPARISON_GROUPS.get(args.group, COMPARISON_GROUPS["g7_rates"])

    # ── Load or fetch data ────────────────────────────────────────────────────
    if args.data:
        if not args.quiet:
            print(f"Loading data from {args.data}...", file=sys.stderr)
        data = load_intl_data(args.data)
    elif args.fetch:
        if not args.api_key:
            print("ERROR: --fetch requires --api-key or $FRED_API_KEY", file=sys.stderr)
            sys.exit(1)
        if not args.quiet:
            print(f"Fetching data for: {', '.join(countries)}", file=sys.stderr)
        data = fetch_all_intl(args.api_key, countries,
                              start_date=args.start_date, quiet=args.quiet)
    else:
        # No data source — print help
        parser.print_help()
        sys.exit(0)

    # ── Save data ─────────────────────────────────────────────────────────────
    if args.output:
        serialized = serialize_intl_data(data)
        with open(args.output, "w") as f:
            json.dump(serialized, f, indent=2)
        if not args.quiet:
            print(f"Data saved: {args.output}", file=sys.stderr)

    # ── Build snapshot table ───────────────────────────────────────────────────
    rows = build_snapshot_table(data, countries)
    print_snapshot_table(rows)

    # ── Analysis text ──────────────────────────────────────────────────────────
    print(analyze_policy_divergence(rows))
    print()
    print(analyze_inflation_comparison(rows))

    # ── Chart ──────────────────────────────────────────────────────────────────
    if args.chart:
        if args.compare == "rates":
            chart_rates_comparison(data, countries, args.chart, args.quiet)
        elif args.compare == "inflation":
            chart_inflation_comparison(data, countries, args.chart, args.quiet)
        elif args.compare == "dashboard":
            chart_dashboard(data, countries, args.chart, args.quiet)
        elif args.compare == "snapshot":
            chart_snapshot_bars(rows, args.chart, args.quiet)


if __name__ == "__main__":
    main()
