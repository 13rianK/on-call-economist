#!/usr/bin/env python3
"""
scenario_builder.py — Economic Scenario Analysis for On-Call Economist

Compares current FRED data against four canonical macro scenarios:
  1. soft_landing        — inflation falling, growth intact, unemployment stable
  2. recession           — rising unemployment, falling output, tightening credit
  3. stagflation         — high/sticky inflation + rising unemployment + weak growth
  4. inflation_reaccel   — inflation turning back up after apparent cooling

For each scenario, computes an alignment score (0–100%) by checking whether
current indicator levels and recent trajectories match the scenario template.
Outputs structured JSON for use in SKILL.md analytical flows.

Usage:
  python scenario_builder.py --data /tmp/fred_data.json --scenario soft_landing
  python scenario_builder.py --data /tmp/fred_data.json --scenario all --chart /tmp/scenarios.png
  python scenario_builder.py --data /tmp/fred_data.json --scenario all --output /tmp/scenarios.json
  python scenario_builder.py --fetch --api-key $FRED_API_KEY --scenario all
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta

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
# SCENARIO TEMPLATES
# Each template defines:
#   indicators: dict of FRED series → indicator spec
#   Each spec has:
#     direction: "up" | "down" | "neutral" — expected direction for this scenario
#     level_check: lambda(value) → True if level is consistent with scenario
#     weight: relative importance (0–1), sum across indicators = 1.0
#     description: human-readable interpretation
#     context: short note on what this indicator means in this scenario
# ─────────────────────────────────────────────────────────────────────────────

SCENARIO_TEMPLATES = {

    "soft_landing": {
        "label": "Soft Landing",
        "tagline": "Inflation falls to target while unemployment stays low and growth continues",
        "narrative": (
            "A soft landing occurs when the Fed successfully cools inflation "
            "without triggering a recession. Key signatures: core inflation "
            "declining toward 2%, unemployment stable (not rising sharply), "
            "real GDP growth positive (though below trend), and the yield curve "
            "steepening as rate-cut expectations build. Financial conditions "
            "easing, not tightening."
        ),
        "historical_parallels": ["1994–1995 Greenspan tightening cycle", "1998 mid-cycle adjustment"],
        "key_risk": "Labor market re-acceleration or supply shock that re-ignites inflation",
        "indicators": {
            "CPILFESL": {
                "label": "Core CPI (YoY %)",
                "direction": "down",
                "level_check": lambda v: v < 3.5,
                "weight": 0.20,
                "context": "Core inflation should be clearly declining toward 2% target",
            },
            "UNRATE": {
                "label": "Unemployment Rate (%)",
                "direction": "neutral",
                "level_check": lambda v: 3.0 <= v <= 4.5,
                "weight": 0.20,
                "context": "Unemployment stable in historically low range — no recession signal",
            },
            "GDPC1": {
                "label": "Real GDP Growth (QoQ ann. %)",
                "direction": "neutral",
                "level_check": lambda v: v > 0,
                "weight": 0.15,
                "context": "Positive GDP growth confirms no recession",
            },
            "T10Y2Y": {
                "label": "10Y–2Y Yield Spread (bps)",
                "direction": "up",
                "level_check": lambda v: v > -50,
                "weight": 0.15,
                "context": "Yield curve uninverting as Fed cuts signal soft landing",
            },
            "FEDFUNDS": {
                "label": "Fed Funds Rate (%)",
                "direction": "down",
                "level_check": lambda v: v < 5.5,
                "weight": 0.15,
                "context": "Fed has begun or is expected to begin cutting rates",
            },
            "STLFSI4": {
                "label": "St. Louis Financial Stress Index",
                "direction": "down",
                "level_check": lambda v: v < 0.5,
                "weight": 0.15,
                "context": "Financial conditions stable or easing — no credit crunch",
            },
        },
    },

    "recession": {
        "label": "Recession",
        "tagline": "Economic contraction with rising unemployment and tightening financial conditions",
        "narrative": (
            "A recession is broadly defined as two consecutive quarters of "
            "negative real GDP growth, typically accompanied by rising unemployment, "
            "falling industrial production, and tightening credit. Key early signals: "
            "Sahm Rule trigger (unemployment 3-month average rises 0.5pp above prior-year low), "
            "inverted yield curve (historically reliable 12–18 month leading indicator), "
            "and deteriorating financial stress. Recessions often follow aggressive Fed tightening cycles."
        ),
        "historical_parallels": ["2001 dotcom bust", "2007–2009 GFC", "2020 COVID shock"],
        "key_risk": "Debt-deflation spiral, financial contagion, or commodity supply shock deepening contraction",
        "indicators": {
            "UNRATE": {
                "label": "Unemployment Rate (%)",
                "direction": "up",
                "level_check": lambda v: v > 4.5,
                "weight": 0.20,
                "context": "Unemployment rising — key recession confirmation indicator",
            },
            "SAHMREALTIME": {
                "label": "Sahm Rule Recession Indicator",
                "direction": "up",
                "level_check": lambda v: v >= 0.5,
                "weight": 0.20,
                "context": "Sahm Rule triggered at 0.5pp — historically confirms recession start",
            },
            "INDPRO": {
                "label": "Industrial Production Index",
                "direction": "down",
                "level_check": lambda v: True,  # check direction only
                "weight": 0.15,
                "context": "Industrial output contracting is a key NBER recession marker",
            },
            "T10Y2Y": {
                "label": "10Y–2Y Yield Spread (bps)",
                "direction": "down",
                "level_check": lambda v: v < 0,
                "weight": 0.20,
                "context": "Inverted yield curve — historically predicts recession 12–18 months ahead",
            },
            "STLFSI4": {
                "label": "St. Louis Financial Stress Index",
                "direction": "up",
                "level_check": lambda v: v > 1.0,
                "weight": 0.15,
                "context": "Elevated financial stress signals credit tightening and systemic risk",
            },
            "JTSJOL": {
                "label": "Job Openings (000s)",
                "direction": "down",
                "level_check": lambda v: v < 8000,
                "weight": 0.10,
                "context": "Sharp decline in job openings precedes payroll weakness",
            },
        },
    },

    "stagflation": {
        "label": "Stagflation",
        "tagline": "Sticky high inflation combined with rising unemployment and weak growth",
        "narrative": (
            "Stagflation — the combination of stagnant growth and high inflation — "
            "is the Fed's worst nightmare because the two mandates (price stability "
            "and maximum employment) directly conflict. Fighting inflation requires "
            "tighter policy, which worsens unemployment. Key signatures: core inflation "
            "elevated AND rising unemployment (or weak growth), supply-side shock "
            "(oil/commodities), rising inflation expectations, and a Fed caught between "
            "its two mandates. Classic case: 1970s oil shock stagflation."
        ),
        "historical_parallels": ["1973–74 OPEC oil shock", "1979–80 Volcker era", "2022 post-COVID supply shock"],
        "key_risk": "Wage-price spiral entrenching inflation expectations; policy credibility loss",
        "indicators": {
            "CPILFESL": {
                "label": "Core CPI (YoY %)",
                "direction": "up",
                "level_check": lambda v: v > 3.5,
                "weight": 0.20,
                "context": "Core inflation elevated and not clearly declining — the 'stag-FLATION' component",
            },
            "UNRATE": {
                "label": "Unemployment Rate (%)",
                "direction": "up",
                "level_check": lambda v: v > 4.5,
                "weight": 0.20,
                "context": "Unemployment rising simultaneously — the 'STAGN-ation' component",
            },
            "DCOILWTICO": {
                "label": "WTI Crude Oil Price ($/bbl)",
                "direction": "up",
                "level_check": lambda v: v > 80,
                "weight": 0.15,
                "context": "Elevated oil prices are a key supply-side inflation driver in stagflation",
            },
            "T5YIE": {
                "label": "5Y Breakeven Inflation Rate (%)",
                "direction": "up",
                "level_check": lambda v: v > 2.5,
                "weight": 0.20,
                "context": "Inflation expectations becoming unanchored — the most dangerous sign",
            },
            "GDPC1": {
                "label": "Real GDP Growth (QoQ ann. %)",
                "direction": "down",
                "level_check": lambda v: v < 1.5,
                "weight": 0.15,
                "context": "Weak or negative GDP growth alongside high inflation is the stagflation signature",
            },
            "FEDFUNDS": {
                "label": "Fed Funds Rate (%)",
                "direction": "up",
                "level_check": lambda v: v > 4.0,
                "weight": 0.10,
                "context": "Fed forced to hold rates high despite weak growth — the policy bind",
            },
        },
    },

    "inflation_reaccel": {
        "label": "Inflation Reacceleration",
        "tagline": "Inflation turns back up after apparent cooling, threatening 'last mile' progress",
        "narrative": (
            "Inflation reacceleration — sometimes called 'second wave' inflation — "
            "occurs when inflation falls from peak but then stalls or reverses before "
            "reaching the 2% target. Common causes: premature easing by the Fed, "
            "renewed commodity price spikes, persistent services inflation (wages), "
            "or fiscal stimulus re-igniting demand. The 1970s saw two inflation waves "
            "because the Fed eased too early after the first decline. Key signatures: "
            "core inflation trend reversing upward, breakeven rates rising, and Fed "
            "communications turning more hawkish."
        ),
        "historical_parallels": ["1974–75 and 1978–80 double-dip inflation", "Post-COVID 're-ignition' risk"],
        "key_risk": "Loss of Fed credibility requiring an even more painful Volcker-style tightening",
        "indicators": {
            "CPILFESL": {
                "label": "Core CPI (YoY %)",
                "direction": "up",
                "level_check": lambda v: v > 2.5,
                "weight": 0.25,
                "context": "Core CPI reversing higher after apparent cooling — primary signal",
            },
            "T5YIE": {
                "label": "5Y Breakeven Inflation Rate (%)",
                "direction": "up",
                "level_check": lambda v: v > 2.3,
                "weight": 0.20,
                "context": "Market-implied inflation expectations rising — forward-looking warning",
            },
            "CES0500000003": {
                "label": "Average Hourly Earnings (YoY %)",
                "direction": "up",
                "level_check": lambda v: v > 4.0,
                "weight": 0.20,
                "context": "Wage growth remaining elevated — sustains services inflation",
            },
            "DCOILWTICO": {
                "label": "WTI Crude Oil Price ($/bbl)",
                "direction": "up",
                "level_check": lambda v: v > 75,
                "weight": 0.15,
                "context": "Oil price re-acceleration feeds headline inflation first, then core",
            },
            "FEDFUNDS": {
                "label": "Fed Funds Rate (%)",
                "direction": "down",
                "level_check": lambda v: v < 4.5,
                "weight": 0.10,
                "context": "Fed cutting prematurely despite sticky inflation",
            },
            "UMCSENT": {
                "label": "Consumer Sentiment (UMich)",
                "direction": "down",
                "level_check": lambda v: v < 75,
                "weight": 0.10,
                "context": "Declining sentiment signals households experiencing renewed price pressure",
            },
        },
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# DATA LOADING
# ─────────────────────────────────────────────────────────────────────────────

# FRED publishes these as levels (an index, dollars), but the templates above
# compare them as growth rates. The value is the FRED "units" code for that rate:
# pc1 = percent change from a year ago, pca = quarterly change at an annual rate.
GROWTH_RATE_SERIES = {"CPILFESL": "pc1", "CES0500000003": "pc1", "GDPC1": "pca"}


def to_template_units(series_id: str, series: pd.Series) -> pd.Series:
    """Convert a raw FRED series to the units used in SCENARIO_TEMPLATES."""
    unit = GROWTH_RATE_SERIES.get(series_id)
    if unit:
        months = 12 if unit == "pc1" else 3
        # Match on dates, not row counts, so a missing month can't shift the base.
        earlier = series.reindex(series.index - pd.DateOffset(months=months))
        ratio = series / earlier.to_numpy()
        rate = (ratio - 1) if unit == "pc1" else (ratio ** 4 - 1)
        return (rate * 100).dropna()
    if series_id == "T10Y2Y":
        return series * 100  # percentage points to basis points
    return series

def load_fred_data(data_path: str) -> dict[str, pd.Series]:
    """Load FRED data JSON produced by fred_fetch.py."""
    with open(data_path) as f:
        raw = json.load(f)
    raw = raw.get("series", raw)  # fred_fetch.py nests its series under this key
    series_dict = {}
    for series_id, info in raw.items():
        units = "lin"
        if isinstance(info, dict) and "observations" in info:
            obs = info["observations"]
            units = info.get("requested_units", "lin")
        elif isinstance(info, list):
            obs = info
        else:
            continue
        records = []
        for ob in obs:
            if isinstance(ob, dict):
                date = ob.get("date") or ob.get("Date")
                val = ob.get("value") or ob.get("Value")
            else:
                continue
            try:
                records.append((pd.to_datetime(date), float(val)))
            except (ValueError, TypeError):
                continue
        if records:
            idx, vals = zip(*records)
            series = pd.Series(vals, index=pd.DatetimeIndex(idx)).sort_index()
            if units == "lin":
                series = to_template_units(series_id, series)
            elif units != GROWTH_RATE_SERIES.get(series_id):
                print(f"  Warning: {series_id} was fetched with --units {units}, "
                      f"which the scenarios can't use. Skipping it.", file=sys.stderr)
                continue
            if not series.empty:
                series_dict[series_id] = series
    return series_dict


def fetch_fred_data(series_ids: list[str], api_key: str,
                    start_date: str = "2018-01-01") -> dict[str, pd.Series]:
    """Fetch FRED data directly via API."""
    import requests
    series_dict = {}
    base = "https://api.stlouisfed.org/fred/series/observations"
    for sid in series_ids:
        try:
            resp = requests.get(base, params={
                "series_id": sid,
                "api_key": api_key,
                "observation_start": start_date,
                "file_type": "json",
            }, timeout=15)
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
                s = pd.Series(vals, index=pd.DatetimeIndex(idx)).sort_index()
                s = to_template_units(sid, s)
                if s.empty:
                    continue
                series_dict[sid] = s
                print(f"  Fetched {sid}: {len(s)} observations", file=sys.stderr)
        except Exception as e:
            print(f"  Warning: could not fetch {sid}: {e}", file=sys.stderr)
    return series_dict


# ─────────────────────────────────────────────────────────────────────────────
# INDICATOR ANALYSIS HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def get_recent_direction(series: pd.Series, lookback_months: int = 6) -> tuple[str, float]:
    """
    Compute recent trend direction over the last `lookback_months` months.
    Returns (direction, magnitude) where direction is "up" | "down" | "neutral".
    magnitude is the absolute change over the lookback window.
    """
    if series is None or len(series) < 2:
        return "unknown", 0.0
    # Average daily and weekly series by month, so the slope below always means
    # "change per month" and one threshold works for every series.
    series = series.resample("MS").mean().dropna()
    if len(series) < 2:
        return "unknown", 0.0
    cutoff = series.index[-1] - pd.DateOffset(months=lookback_months)
    recent = series[series.index >= cutoff]
    if len(recent) < 2:
        recent = series.tail(min(6, len(series)))
    # fit a simple linear trend
    x = np.arange(len(recent))
    y = recent.values
    if np.std(y) < 1e-10:
        return "neutral", 0.0
    slope = np.polyfit(x, y, 1)[0]
    magnitude = abs(slope * len(recent))
    # threshold: 1% of the mean absolute value to call a direction
    threshold = np.mean(np.abs(y)) * 0.01
    if slope > threshold:
        return "up", magnitude
    elif slope < -threshold:
        return "down", magnitude
    else:
        return "neutral", magnitude


def get_latest_value(series: pd.Series) -> tuple[float | None, str | None]:
    """Return the most recent non-NaN value and its date."""
    if series is None or series.empty:
        return None, None
    valid = series.dropna()
    if valid.empty:
        return None, None
    return float(valid.iloc[-1]), valid.index[-1].strftime("%Y-%m")


def direction_match(actual_dir: str, expected_dir: str) -> float:
    """Score 0.0–1.0 for direction alignment."""
    if expected_dir == "neutral":
        return 1.0  # neutral doesn't penalize any direction
    if actual_dir == "unknown":
        return 0.5  # no data, partial credit
    if actual_dir == expected_dir:
        return 1.0
    if actual_dir == "neutral":
        return 0.5  # mixed signal
    return 0.0  # opposite direction


# ─────────────────────────────────────────────────────────────────────────────
# CORE SCENARIO SCORER
# ─────────────────────────────────────────────────────────────────────────────

def score_scenario(scenario_name: str, series_dict: dict[str, pd.Series]) -> dict:
    """
    Score the current data against a scenario template.
    Returns a result dict with alignment score, indicator details, and narrative.
    """
    template = SCENARIO_TEMPLATES[scenario_name]
    indicators = template["indicators"]

    results = []
    total_weight = 0.0
    weighted_score = 0.0
    missing_series = []

    for series_id, spec in indicators.items():
        series = series_dict.get(series_id)
        value, date = get_latest_value(series)

        if value is None:
            missing_series.append(series_id)
            # still include in output but mark as missing
            results.append({
                "series_id": series_id,
                "label": spec["label"],
                "context": spec["context"],
                "latest_value": None,
                "latest_date": None,
                "expected_direction": spec["direction"],
                "actual_direction": "unknown",
                "level_consistent": None,
                "direction_score": 0.5,
                "level_score": 0.5,
                "combined_score": 0.5,
                "weight": spec["weight"],
                "status": "missing",
            })
            total_weight += spec["weight"]
            weighted_score += spec["weight"] * 0.5
            continue

        actual_dir, magnitude = get_recent_direction(series)
        dir_score = direction_match(actual_dir, spec["direction"])

        # level check
        try:
            level_ok = spec["level_check"](value)
        except Exception:
            level_ok = None
        level_score = 1.0 if level_ok else (0.5 if level_ok is None else 0.0)

        # Combined: 60% direction, 40% level
        # For "neutral" direction specs, weight 100% level
        if spec["direction"] == "neutral":
            combined = level_score
        else:
            combined = 0.6 * dir_score + 0.4 * level_score

        results.append({
            "series_id": series_id,
            "label": spec["label"],
            "context": spec["context"],
            "latest_value": round(value, 3),
            "latest_date": date,
            "expected_direction": spec["direction"],
            "actual_direction": actual_dir,
            "level_consistent": level_ok,
            "direction_score": round(dir_score, 2),
            "level_score": round(level_score, 2),
            "combined_score": round(combined, 2),
            "weight": spec["weight"],
            "status": "ok",
        })
        total_weight += spec["weight"]
        weighted_score += spec["weight"] * combined

    alignment_score = (weighted_score / total_weight * 100) if total_weight > 0 else 0.0

    # Interpret the alignment
    if alignment_score >= 75:
        interpretation = "Strong alignment — data is broadly consistent with this scenario"
    elif alignment_score >= 55:
        interpretation = "Moderate alignment — mixed signals, some indicators consistent"
    elif alignment_score >= 35:
        interpretation = "Weak alignment — most indicators inconsistent with this scenario"
    else:
        interpretation = "Very low alignment — data argues strongly against this scenario"

    # Identify confirming and contradicting indicators
    confirming = [r for r in results if r["combined_score"] >= 0.7 and r["status"] == "ok"]
    contradicting = [r for r in results if r["combined_score"] <= 0.3 and r["status"] == "ok"]

    return {
        "scenario": scenario_name,
        "label": template["label"],
        "tagline": template["tagline"],
        "narrative": template["narrative"],
        "historical_parallels": template["historical_parallels"],
        "key_risk": template["key_risk"],
        "alignment_score": round(alignment_score, 1),
        "interpretation": interpretation,
        "indicators": results,
        "confirming_indicators": [r["label"] for r in confirming],
        "contradicting_indicators": [r["label"] for r in contradicting],
        "missing_series": missing_series,
        "scored_at": datetime.utcnow().isoformat() + "Z",
    }


# ─────────────────────────────────────────────────────────────────────────────
# MULTI-SCENARIO SUMMARY
# ─────────────────────────────────────────────────────────────────────────────

def score_all_scenarios(series_dict: dict[str, pd.Series]) -> dict:
    """Score all four scenarios and return a comparative summary."""
    scores = {}
    for name in SCENARIO_TEMPLATES:
        scores[name] = score_scenario(name, series_dict)

    ranked = sorted(scores.values(), key=lambda x: x["alignment_score"], reverse=True)

    # Build a narrative "current macro landscape" summary
    top = ranked[0]
    second = ranked[1]
    bottom = ranked[-1]

    if top["alignment_score"] >= 65:
        narrative = (
            f"The current data most strongly aligns with the **{top['label']}** scenario "
            f"({top['alignment_score']:.0f}% alignment). "
            f"{top['tagline']}. "
        )
        if second["alignment_score"] >= 45:
            narrative += (
                f"However, there are also signals consistent with a **{second['label']}** "
                f"trajectory ({second['alignment_score']:.0f}% alignment) — "
                f"this warrants monitoring."
            )
    else:
        narrative = (
            f"No single scenario dominates the current data. "
            f"The closest match is **{top['label']}** ({top['alignment_score']:.0f}%), "
            f"but signals are mixed. This uncertainty itself is meaningful — "
            f"the economy may be at an inflection point."
        )

    return {
        "summary": {
            "landscape_narrative": narrative,
            "top_scenario": top["label"],
            "top_score": top["alignment_score"],
            "ranked_scenarios": [
                {
                    "rank": i + 1,
                    "scenario": r["scenario"],
                    "label": r["label"],
                    "alignment_score": r["alignment_score"],
                    "interpretation": r["interpretation"],
                    "confirming": r["confirming_indicators"],
                    "contradicting": r["contradicting_indicators"],
                }
                for i, r in enumerate(ranked)
            ],
        },
        "scenarios": scores,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }


# ─────────────────────────────────────────────────────────────────────────────
# CHARTING
# ─────────────────────────────────────────────────────────────────────────────

SCENARIO_COLORS = {
    "soft_landing": "#2ecc71",       # green
    "recession": "#e74c3c",          # red
    "stagflation": "#e67e22",        # orange
    "inflation_reaccel": "#9b59b6",  # purple
}

SCENARIO_ORDER = ["soft_landing", "recession", "stagflation", "inflation_reaccel"]


def chart_scenario_dashboard(all_results: dict, output_path: str, quiet: bool = False):
    """
    Create a 2×2 dashboard showing alignment scores for all four scenarios,
    plus a radar chart / bar comparison and key indicator table.
    """
    scores = all_results["scenarios"]
    summary = all_results["summary"]

    fig = plt.figure(figsize=(16, 12))
    fig.patch.set_facecolor("#0f1117")
    gs = gridspec.GridSpec(3, 4, figure=fig, hspace=0.45, wspace=0.4)

    # ── Row 0: Alignment bar chart (spans full width) ─────────────────────────
    ax_bar = fig.add_subplot(gs[0, :])
    ax_bar.set_facecolor("#1a1d27")

    scenario_labels = [SCENARIO_TEMPLATES[s]["label"] for s in SCENARIO_ORDER]
    scenario_scores = [scores[s]["alignment_score"] for s in SCENARIO_ORDER]
    colors = [SCENARIO_COLORS[s] for s in SCENARIO_ORDER]

    bars = ax_bar.barh(scenario_labels[::-1], scenario_scores[::-1],
                       color=colors[::-1], height=0.6, zorder=2)

    # threshold lines
    for thresh, label in [(75, "Strong"), (55, "Moderate"), (35, "Weak")]:
        ax_bar.axvline(x=thresh, color="#555", linewidth=0.8, linestyle="--", zorder=1)
        ax_bar.text(thresh + 0.5, -0.55, label, color="#888", fontsize=7,
                   va="top", ha="left")

    # score labels on bars
    for bar, score in zip(bars, scenario_scores[::-1]):
        ax_bar.text(bar.get_width() + 1, bar.get_y() + bar.get_height() / 2,
                   f"{score:.0f}%", va="center", ha="left", color="white",
                   fontsize=10, fontweight="bold")

    ax_bar.set_xlim(0, 115)
    ax_bar.set_xlabel("Alignment Score (%)", color="white", fontsize=9)
    ax_bar.set_title("Scenario Alignment — How Well Does Current Data Fit Each Scenario?",
                     color="white", fontsize=12, fontweight="bold", pad=8)
    ax_bar.tick_params(colors="white", labelsize=9)
    for spine in ax_bar.spines.values():
        spine.set_edgecolor("#333")
    ax_bar.set_facecolor("#1a1d27")
    ax_bar.grid(axis="x", color="#333", linewidth=0.5, zorder=0)

    # ── Rows 1–2: Per-scenario detail panels (2×2) ───────────────────────────
    panel_positions = [(1, 0), (1, 2), (2, 0), (2, 2)]
    for (row, col), scenario_name in zip(panel_positions, SCENARIO_ORDER):
        ax = fig.add_subplot(gs[row, col:col + 2])
        ax.set_facecolor("#1a1d27")

        result = scores[scenario_name]
        color = SCENARIO_COLORS[scenario_name]
        template = SCENARIO_TEMPLATES[scenario_name]
        indicators = [r for r in result["indicators"] if r["status"] == "ok"]

        if not indicators:
            ax.text(0.5, 0.5, "No data available", transform=ax.transAxes,
                   ha="center", va="center", color="#888", fontsize=9)
        else:
            ind_labels = [r["label"].split("(")[0].strip()[:24] for r in indicators]
            ind_scores = [r["combined_score"] * 100 for r in indicators]
            ind_colors = [
                "#2ecc71" if s >= 70 else ("#e67e22" if s >= 40 else "#e74c3c")
                for s in ind_scores
            ]
            y_pos = range(len(ind_labels))
            ax.barh(list(y_pos), ind_scores, color=ind_colors, height=0.6, zorder=2)
            ax.axvline(x=50, color="#555", linewidth=0.8, linestyle="--", zorder=1)
            ax.set_xlim(0, 120)
            ax.set_yticks(list(y_pos))
            ax.set_yticklabels(ind_labels, color="white", fontsize=7.5)
            ax.tick_params(axis="x", colors="#888", labelsize=7)
            for s, score in enumerate(ind_scores):
                ax.text(score + 1, s, f"{score:.0f}%", va="center", ha="left",
                       color="white", fontsize=7)

        # Title with alignment badge
        title_line = f"{template['label']}"
        ax.set_title(
            title_line, color=color, fontsize=10, fontweight="bold",
            loc="left", pad=4
        )
        # Add alignment score as right-side annotation
        ax.text(0.98, 1.05, f"{result['alignment_score']:.0f}%",
               transform=ax.transAxes, ha="right", va="bottom",
               color=color, fontsize=12, fontweight="bold")

        for spine in ax.spines.values():
            spine.set_edgecolor("#333")
        ax.grid(axis="x", color="#333", linewidth=0.4, zorder=0)

    # ── Top annotation ─────────────────────────────────────────────────────────
    top_label = summary["top_scenario"]
    top_score = summary["top_score"]
    fig.text(0.5, 0.97,
             f"Current macro landscape: Closest to '{top_label}' ({top_score:.0f}% alignment)",
             ha="center", va="top", color="white", fontsize=11, fontstyle="italic")

    fig.text(0.5, 0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)

    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


def chart_single_scenario(result: dict, series_dict: dict[str, pd.Series],
                           output_path: str, quiet: bool = False):
    """
    Detailed chart for a single scenario: time series of key indicators.
    """
    template = SCENARIO_TEMPLATES[result["scenario"]]
    color = SCENARIO_COLORS[result["scenario"]]
    indicators = [r for r in result["indicators"] if r["status"] == "ok"]
    n = len(indicators)
    if n == 0:
        if not quiet:
            print("No indicators available for chart.", file=sys.stderr)
        return

    cols = 2
    rows = (n + 1) // 2
    fig, axes = plt.subplots(rows, cols, figsize=(14, 3.5 * rows))
    fig.patch.set_facecolor("#0f1117")
    axes_flat = axes.flatten() if n > 1 else [axes]

    for i, ind_result in enumerate(indicators):
        ax = axes_flat[i]
        ax.set_facecolor("#1a1d27")
        series_id = ind_result["series_id"]
        series = series_dict.get(series_id)
        if series is not None and not series.empty:
            # last 5 years
            cutoff = series.index[-1] - pd.DateOffset(years=5)
            plot_data = series[series.index >= cutoff].dropna()
            score_color = (
                "#2ecc71" if ind_result["combined_score"] >= 0.7
                else ("#e67e22" if ind_result["combined_score"] >= 0.4
                      else "#e74c3c")
            )
            ax.plot(plot_data.index, plot_data.values, color=score_color,
                   linewidth=2, zorder=3)
            ax.fill_between(plot_data.index, plot_data.values,
                           alpha=0.12, color=score_color, zorder=2)
            # Latest value marker
            latest_val = ind_result["latest_value"]
            ax.axhline(y=latest_val, color="#555", linewidth=0.8,
                      linestyle="--", zorder=1)
            ax.text(plot_data.index[-1], latest_val,
                   f" {latest_val:.2f}", color="white", fontsize=8,
                   va="bottom", ha="left")
        else:
            ax.text(0.5, 0.5, "No data", transform=ax.transAxes,
                   ha="center", va="center", color="#888", fontsize=9)

        ax.set_title(
            f"{ind_result['label'][:36]}\n"
            f"Alignment: {ind_result['combined_score']*100:.0f}% | {ind_result['context'][:55]}",
            color="white", fontsize=7.5, loc="left"
        )
        ax.tick_params(colors="#888", labelsize=7)
        for spine in ax.spines.values():
            spine.set_edgecolor("#333")
        ax.grid(color="#333", linewidth=0.4, zorder=0)

    # Hide unused axes
    for j in range(i + 1, len(axes_flat)):
        axes_flat[j].set_visible(False)

    fig.suptitle(
        f"{template['label']} Scenario — {result['alignment_score']:.0f}% Alignment\n"
        f"{template['tagline']}",
        color=color, fontsize=13, fontweight="bold", y=1.01
    )
    fig.text(0.5, -0.01,
             f"On-Call Economist | FRED data | Generated {datetime.now().strftime('%Y-%m-%d')}",
             ha="center", va="bottom", color="#555", fontsize=7)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    if not quiet:
        print(f"Chart saved: {output_path}", file=sys.stderr)


# ─────────────────────────────────────────────────────────────────────────────
# FORMATTED PRINT OUTPUT
# ─────────────────────────────────────────────────────────────────────────────

def print_scenario_result(result: dict):
    """Pretty-print a single scenario result to stdout."""
    score = result["alignment_score"]
    bar_len = int(score / 2)
    bar = "█" * bar_len + "░" * (50 - bar_len)
    print(f"\n{'='*65}")
    print(f"SCENARIO: {result['label'].upper()}")
    print(f"{'='*65}")
    print(f"Alignment Score: {score:.1f}%  [{bar}]")
    print(f"Interpretation:  {result['interpretation']}")
    print(f"\nTagline: {result['tagline']}")
    print(f"\nNarrative:\n  {result['narrative'][:400]}...")
    print(f"\nHistorical parallels: {', '.join(result['historical_parallels'])}")
    print(f"Key risk: {result['key_risk']}")
    if result["confirming_indicators"]:
        print(f"\n✓ Confirming indicators: {', '.join(result['confirming_indicators'])}")
    if result["contradicting_indicators"]:
        print(f"✗ Contradicting indicators: {', '.join(result['contradicting_indicators'])}")
    if result["missing_series"]:
        print(f"  Missing data: {', '.join(result['missing_series'])}")
    print(f"\n{'─'*65}")
    print(f"{'Indicator':<35} {'Latest':>10} {'Dir':>8} {'Score':>7}")
    print(f"{'─'*65}")
    for ind in result["indicators"]:
        val = f"{ind['latest_value']:.2f}" if ind["latest_value"] is not None else "N/A"
        dir_sym = {"up": "↑", "down": "↓", "neutral": "→", "unknown": "?"}.get(
            ind["actual_direction"], "?"
        )
        score_str = f"{ind['combined_score']*100:.0f}%"
        status = "✓" if ind["combined_score"] >= 0.7 else ("~" if ind["combined_score"] >= 0.4 else "✗")
        print(f"{status} {ind['label'][:33]:<33} {val:>10} {dir_sym:>8} {score_str:>7}")


def print_summary(all_results: dict):
    """Pretty-print the multi-scenario comparison."""
    summary = all_results["summary"]
    print("\n" + "=" * 65)
    print("MACRO SCENARIO COMPARISON")
    print("=" * 65)
    print(f"\n{summary['landscape_narrative']}")
    print(f"\n{'Rank':<6} {'Scenario':<25} {'Score':>8}  Interpretation")
    print("─" * 65)
    for item in summary["ranked_scenarios"]:
        bar = "█" * int(item["alignment_score"] / 5)
        print(f"#{item['rank']:<5} {item['label']:<25} {item['alignment_score']:>6.1f}%  {bar}")
        if item["confirming"]:
            print(f"       ✓ {', '.join(item['confirming'][:3])}")
        if item["contradicting"]:
            print(f"       ✗ {', '.join(item['contradicting'][:3])}")
    print()


# ─────────────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def get_all_series_ids() -> list[str]:
    """Collect all unique FRED series IDs across all scenario templates."""
    ids = set()
    for template in SCENARIO_TEMPLATES.values():
        ids.update(template["indicators"].keys())
    return sorted(ids)


def main():
    parser = argparse.ArgumentParser(
        description="Scenario alignment scoring for macro economic conditions"
    )
    data_group = parser.add_mutually_exclusive_group(required=True)
    data_group.add_argument("--data", help="Path to fred_fetch.py JSON output")
    data_group.add_argument("--fetch", action="store_true",
                            help="Fetch data directly from FRED (requires --api-key)")
    parser.add_argument("--api-key", default=os.environ.get("FRED_API_KEY"),
                        help="FRED API key (default: $FRED_API_KEY)")
    parser.add_argument("--scenario", default="all",
                        choices=list(SCENARIO_TEMPLATES.keys()) + ["all"],
                        help="Scenario to score (default: all)")
    parser.add_argument("--output", help="Save JSON results to this path")
    parser.add_argument("--chart", help="Save chart PNG to this path")
    parser.add_argument("--start-date", default="2018-01-01",
                        help="Start date for FRED fetch (default: 2018-01-01)")
    parser.add_argument("--quiet", action="store_true",
                        help="Suppress stderr progress output")

    args = parser.parse_args()

    # ── Load data ─────────────────────────────────────────────────────────────
    if args.fetch:
        if not args.api_key:
            print("ERROR: --fetch requires --api-key or $FRED_API_KEY", file=sys.stderr)
            sys.exit(1)
        all_ids = get_all_series_ids()
        if not args.quiet:
            print(f"Fetching {len(all_ids)} FRED series...", file=sys.stderr)
        series_dict = fetch_fred_data(all_ids, args.api_key, args.start_date)
    else:
        series_dict = load_fred_data(args.data)

    if not args.quiet:
        print(f"Loaded {len(series_dict)} series: {', '.join(sorted(series_dict.keys())[:8])}...",
              file=sys.stderr)

    # ── Score scenarios ───────────────────────────────────────────────────────
    if args.scenario == "all":
        result = score_all_scenarios(series_dict)
        print_summary(result)
        if args.chart:
            chart_scenario_dashboard(result, args.chart, quiet=args.quiet)
    else:
        result = score_scenario(args.scenario, series_dict)
        print_scenario_result(result)
        if args.chart:
            chart_single_scenario(result, series_dict, args.chart, quiet=args.quiet)

    # ── Output JSON ───────────────────────────────────────────────────────────
    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2, default=str)
        if not args.quiet:
            print(f"Results saved: {args.output}", file=sys.stderr)
    else:
        # Print compact JSON to stdout for piping
        print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
