#!/usr/bin/env python3
"""
market_indicators.py — Real-time market data fetcher for on-call-economist skill

Fetches live financial market data using yfinance covering:
  - Treasury yields (^TNX, ^FVX, ^IRX)
  - Equity indices and sector ETFs (^GSPC, ^IXIC, XLF, XLE, XLV, XLY, XLK, XLI)
  - Credit proxies (HYG, LQD)
  - FX rates (DX-Y.NYB, EURUSD=X, JPYUSD=X)
  - Commodities (CL=F, GC=F)
  - Volatility (^VIX)

Outputs JSON with: latest value, 1-day change, 1-week change, 52-week percentile.

Usage:
  python market_indicators.py --output /tmp/markets.json
  python market_indicators.py --sectors --output /tmp/sectors.json
  python market_indicators.py --fx --output /tmp/fx.json
  python market_indicators.py --all --output /tmp/all_markets.json
"""

import argparse
import json
import sys
import os
import subprocess
from datetime import datetime, timedelta


def install_deps():
    """Auto-install yfinance and pandas if not present."""
    try:
        import yfinance
        import pandas
    except ImportError:
        print("Installing required packages (yfinance, pandas)...", file=sys.stderr)
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-q",
            "yfinance", "pandas", "--break-system-packages"
        ])
        print("Done.", file=sys.stderr)


install_deps()

import yfinance as yf
import pandas as pd
import numpy as np


# ── Ticker groups ──────────────────────────────────────────────────────────────

TREASURY_YIELDS = {
    "^IRX": "3-Month T-Bill",
    "^FVX": "5-Year Treasury",
    "^TNX": "10-Year Treasury",
    "^TYX": "30-Year Treasury",
}

EQUITY_INDICES = {
    "^GSPC": "S&P 500",
    "^IXIC": "NASDAQ Composite",
    "^DJI": "Dow Jones Industrial",
    "^RUT": "Russell 2000 (Small Cap)",
}

SECTOR_ETFS = {
    "XLF": "Financials",
    "XLE": "Energy",
    "XLV": "Health Care",
    "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples",
    "XLK": "Technology",
    "XLI": "Industrials",
    "XLRE": "Real Estate",
    "XLU": "Utilities",
    "XLB": "Materials",
    "XLC": "Communication Services",
}

CREDIT_PROXIES = {
    "HYG": "High Yield Corp Bonds (HYG ETF)",
    "LQD": "Investment Grade Corp Bonds (LQD ETF)",
    "TLT": "Long-Term Treasuries (TLT ETF)",
    "EMB": "Emerging Market Bonds (EMB ETF)",
}

FX_RATES = {
    "DX-Y.NYB": "US Dollar Index (DXY)",
    "EURUSD=X": "EUR/USD",
    "JPYUSD=X": "JPY/USD",
    "GBPUSD=X": "GBP/USD",
    "USDCNY=X": "USD/CNY",
}

COMMODITIES = {
    "CL=F": "WTI Crude Oil",
    "BZ=F": "Brent Crude Oil",
    "GC=F": "Gold",
    "SI=F": "Silver",
    "NG=F": "Natural Gas",
}

VOLATILITY = {
    "^VIX": "CBOE Volatility Index (VIX)",
    "^VVIX": "VIX of VIX (VVIX)",
    "MOVE": "MOVE Index (Bond Volatility)",
}

# Core snapshot — the most important tickers for a quick market read
CORE_SNAPSHOT = {
    **TREASURY_YIELDS,
    **EQUITY_INDICES,
    "HYG": "High Yield Corp Bonds (HYG ETF)",
    "LQD": "Investment Grade Corp Bonds (LQD ETF)",
    "DX-Y.NYB": "US Dollar Index (DXY)",
    "EURUSD=X": "EUR/USD",
    "CL=F": "WTI Crude Oil",
    "GC=F": "Gold",
    "^VIX": "CBOE Volatility Index (VIX)",
}


# ── Data fetching ──────────────────────────────────────────────────────────────

def fetch_ticker_data(tickers: dict, period: str = "1y") -> dict:
    """
    Fetch historical data for a dict of {ticker: label}.
    Returns structured records with latest value, 1-day/1-week change, percentile.
    """
    results = {}
    symbols = list(tickers.keys())

    try:
        # Download all tickers in one batch call (faster)
        raw = yf.download(symbols, period=period, auto_adjust=True, progress=False)
    except Exception as e:
        print(f"Warning: batch download failed ({e}), falling back to individual.", file=sys.stderr)
        raw = None

    for symbol, label in tickers.items():
        try:
            if raw is not None and len(symbols) > 1:
                # Multi-ticker download uses MultiIndex columns
                if hasattr(raw.columns, 'levels'):
                    close_col = ('Close', symbol)
                    if close_col not in raw.columns:
                        raise KeyError(f"No Close data for {symbol}")
                    series = raw[close_col].dropna()
                else:
                    # Single-level (only one ticker came back)
                    series = raw['Close'].dropna()
            else:
                # Individual download fallback
                ticker_obj = yf.Ticker(symbol)
                hist = ticker_obj.history(period=period)
                if hist.empty:
                    raise ValueError(f"No data returned for {symbol}")
                series = hist['Close'].dropna()

            if len(series) < 2:
                raise ValueError(f"Insufficient data for {symbol}")

            latest = float(series.iloc[-1])
            prev_day = float(series.iloc[-2]) if len(series) >= 2 else latest

            # 1-week change (~5 trading days)
            week_ago_idx = max(0, len(series) - 6)
            prev_week = float(series.iloc[week_ago_idx])

            # 52-week percentile position
            percentile_52w = float(np.percentile(
                [series.iloc[-1] >= v for v in series],
                100
            ))
            # More accurate: percent of historical values below current
            pct_rank = float((series < latest).mean() * 100)

            # Decide formatting based on ticker type
            is_yield = symbol in TREASURY_YIELDS
            is_vix = symbol in (list(VOLATILITY.keys()) + ["^VIX"])
            is_fx = symbol in FX_RATES
            is_pct = is_yield or is_vix

            day_chg = latest - prev_day
            week_chg = latest - prev_week

            results[symbol] = {
                "label": label,
                "latest": round(latest, 4 if is_fx else 2),
                "unit": "%" if is_pct else ("index" if symbol.startswith("^") else "price"),
                "day_change": round(day_chg, 4 if is_fx else 3 if is_pct else 2),
                "day_change_pct": round((day_chg / prev_day) * 100, 2) if not is_pct else None,
                "week_change": round(week_chg, 4 if is_fx else 3 if is_pct else 2),
                "week_change_pct": round((week_chg / prev_week) * 100, 2) if not is_pct else None,
                "percentile_52w": round(pct_rank, 1),
                "series_start": series.index[0].strftime("%Y-%m-%d"),
                "as_of": series.index[-1].strftime("%Y-%m-%d"),
            }

        except Exception as e:
            results[symbol] = {
                "label": label,
                "error": str(e),
                "latest": None,
            }

    return results


def compute_yield_curve_shape(data: dict) -> dict:
    """Derive yield curve slope and inversion status from fetched yield data."""
    t3m = data.get("^IRX", {}).get("latest")
    t5y = data.get("^FVX", {}).get("latest")
    t10y = data.get("^TNX", {}).get("latest")
    t30y = data.get("^TYX", {}).get("latest")

    shape = {}
    if t3m and t10y:
        spread_10y_3m = round(t10y - t3m, 3)
        shape["10y_minus_3m"] = spread_10y_3m
        shape["inverted_10y_3m"] = spread_10y_3m < 0
    if t10y and t5y:
        spread_10y_5y = round(t10y - t5y, 3)
        shape["10y_minus_5y"] = spread_10y_5y
    if t30y and t10y:
        spread_30y_10y = round(t30y - t10y, 3)
        shape["30y_minus_10y"] = spread_30y_10y

    if shape:
        if shape.get("inverted_10y_3m"):
            shape["signal"] = "INVERTED — historically a recession warning (12-18 month lead time)"
        elif shape.get("10y_minus_3m", 999) < 0.5:
            shape["signal"] = "FLAT — approaching inversion, watch carefully"
        else:
            shape["signal"] = "NORMAL — positively sloped curve"

    return shape


def compute_financial_conditions(data: dict) -> dict:
    """
    Compute a simple financial conditions narrative from market data.
    Higher VIX + wider credit spreads + strong dollar = tighter conditions.
    """
    vix = data.get("^VIX", {}).get("latest")
    hyg = data.get("HYG", {}).get("latest")
    dxy = data.get("DX-Y.NYB", {}).get("latest")

    conditions = {}

    if vix:
        if vix < 15:
            conditions["equity_vol"] = f"LOW (VIX={vix:.1f}) — complacent markets"
        elif vix < 20:
            conditions["equity_vol"] = f"BELOW AVERAGE (VIX={vix:.1f}) — calm conditions"
        elif vix < 25:
            conditions["equity_vol"] = f"MODERATE (VIX={vix:.1f}) — some uncertainty"
        elif vix < 35:
            conditions["equity_vol"] = f"ELEVATED (VIX={vix:.1f}) — stress present"
        else:
            conditions["equity_vol"] = f"HIGH (VIX={vix:.1f}) — significant market stress"

    if hyg:
        hyg_pct = data.get("HYG", {}).get("percentile_52w", 50)
        if hyg_pct > 60:
            conditions["credit"] = "LOOSE — HY credit trading near highs (low stress)"
        elif hyg_pct > 40:
            conditions["credit"] = "NEUTRAL — HY credit in mid-range"
        else:
            conditions["credit"] = "TIGHT — HY credit under pressure (elevated spreads)"

    return conditions


# ── Sector rotation analysis ──────────────────────────────────────────────────

def compute_sector_rotation(sector_data: dict) -> dict:
    """Rank sectors by 1-week performance to identify rotation themes."""
    performance = []
    for symbol, info in sector_data.items():
        if info.get("week_change_pct") is not None:
            performance.append({
                "symbol": symbol,
                "sector": info["label"],
                "week_change_pct": info["week_change_pct"],
                "day_change_pct": info.get("day_change_pct", 0),
            })

    performance.sort(key=lambda x: x["week_change_pct"], reverse=True)

    result = {
        "ranked_by_week_performance": performance,
        "top_3_sectors": [p["sector"] for p in performance[:3]],
        "bottom_3_sectors": [p["sector"] for p in performance[-3:]],
    }

    # Interpret rotation theme
    top = result["top_3_sectors"]
    defensive_sectors = {"Health Care", "Consumer Staples", "Utilities"}
    cyclical_sectors = {"Technology", "Financials", "Industrials", "Energy", "Consumer Discretionary"}

    top_defensive = sum(1 for s in top if s in defensive_sectors)
    top_cyclical = sum(1 for s in top if s in cyclical_sectors)

    if top_defensive >= 2:
        result["rotation_theme"] = "DEFENSIVE — investors rotating into safe havens (risk-off)"
    elif top_cyclical >= 2:
        result["rotation_theme"] = "CYCLICAL — risk-on rotation into growth/value plays"
    elif "Energy" in top:
        result["rotation_theme"] = "ENERGY-LED — commodity/inflation trade in play"
    else:
        result["rotation_theme"] = "MIXED — no clear rotation theme"

    return result


# ── Main ───────────────────────────────────────────────────────────────────────

def build_snapshot(include_sectors: bool = False, include_fx: bool = False,
                   include_all: bool = False) -> dict:
    """Build the full market snapshot dict."""

    if include_all:
        tickers = {
            **TREASURY_YIELDS, **EQUITY_INDICES, **SECTOR_ETFS,
            **CREDIT_PROXIES, **FX_RATES, **COMMODITIES, **VOLATILITY,
        }
    elif include_sectors:
        tickers = {**EQUITY_INDICES, **SECTOR_ETFS}
    elif include_fx:
        tickers = {**FX_RATES, **COMMODITIES}
    else:
        tickers = CORE_SNAPSHOT

    print(f"Fetching data for {len(tickers)} tickers...", file=sys.stderr)
    data = fetch_ticker_data(tickers)

    snapshot = {
        "metadata": {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "tickers_requested": len(tickers),
            "tickers_fetched": sum(1 for v in data.values() if v.get("latest") is not None),
        },
        "markets": data,
    }

    # Derived analytics for core snapshot
    if not include_sectors and not include_fx:
        yield_data = {k: v for k, v in data.items() if k in TREASURY_YIELDS}
        snapshot["yield_curve"] = compute_yield_curve_shape(yield_data)
        snapshot["financial_conditions"] = compute_financial_conditions(data)

    if include_sectors or include_all:
        sector_data = {k: v for k, v in data.items() if k in SECTOR_ETFS}
        snapshot["sector_rotation"] = compute_sector_rotation(sector_data)

    return snapshot


def print_summary(snapshot: dict):
    """Print a human-readable summary to stderr for quick review."""
    markets = snapshot.get("markets", {})
    print("\n── MARKET SNAPSHOT ──────────────────────────────────────", file=sys.stderr)

    sections = [
        ("Yields", TREASURY_YIELDS),
        ("Equity Indices", EQUITY_INDICES),
        ("Credit", {"HYG": "HYG", "LQD": "LQD"}),
        ("FX", {"DX-Y.NYB": "DXY", "EURUSD=X": "EUR/USD"}),
        ("Commodities", {"CL=F": "WTI", "GC=F": "Gold"}),
        ("Volatility", {"^VIX": "VIX"}),
    ]

    for section_name, symbols in sections:
        print(f"\n{section_name}:", file=sys.stderr)
        for sym in symbols:
            info = markets.get(sym, {})
            if info.get("latest") is None:
                print(f"  {sym}: N/A", file=sys.stderr)
                continue
            val = info["latest"]
            unit = info.get("unit", "")
            day_chg = info.get("day_change", 0) or 0
            sign = "+" if day_chg >= 0 else ""
            pct = info.get("day_change_pct")
            pct_str = f" ({sign}{pct:.2f}%)" if pct is not None else f" ({sign}{day_chg:.3f})"
            print(f"  {info['label']}: {val}{' ' + unit if unit in ('%',) else ''}{pct_str}", file=sys.stderr)

    yc = snapshot.get("yield_curve", {})
    if yc.get("signal"):
        print(f"\nYield Curve: {yc['signal']}", file=sys.stderr)

    fc = snapshot.get("financial_conditions", {})
    if fc:
        print("\nFinancial Conditions:", file=sys.stderr)
        for k, v in fc.items():
            print(f"  {k}: {v}", file=sys.stderr)

    print("─────────────────────────────────────────────────────────\n", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch real-time market indicator data for macroeconomic analysis."
    )
    parser.add_argument(
        "--output", "-o",
        help="Path to write JSON output. If omitted, prints to stdout."
    )
    parser.add_argument(
        "--sectors", action="store_true",
        help="Include sector ETF breakdown with rotation analysis."
    )
    parser.add_argument(
        "--fx", action="store_true",
        help="Focus on FX rates and commodities."
    )
    parser.add_argument(
        "--all", dest="all_tickers", action="store_true",
        help="Fetch all tickers across all categories."
    )
    parser.add_argument(
        "--quiet", "-q", action="store_true",
        help="Suppress summary output to stderr."
    )
    args = parser.parse_args()

    snapshot = build_snapshot(
        include_sectors=args.sectors,
        include_fx=args.fx,
        include_all=args.all_tickers,
    )

    if not args.quiet:
        print_summary(snapshot)

    output_json = json.dumps(snapshot, indent=2, default=str)

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w") as f:
            f.write(output_json)
        print(f"Market data written to {args.output}", file=sys.stderr)
    else:
        print(output_json)


if __name__ == "__main__":
    main()
