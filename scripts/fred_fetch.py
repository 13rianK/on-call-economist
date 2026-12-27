#!/usr/bin/env python3
"""
FRED Data Fetcher
=================
Fetches economic time series data from the Federal Reserve's FRED database.

Usage:
    python fred_fetch.py --api-key YOUR_KEY --series GDP UNRATE --output data.json
    python fred_fetch.py --api-key YOUR_KEY --series CPIAUCSL --start-date 2020-01-01 --format csv --output data.csv
    python fred_fetch.py --api-key YOUR_KEY --search "unemployment rate" --output search_results.json

Dependencies: requests, pandas (install with: pip install requests pandas --break-system-packages)
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta

try:
    import requests
except ImportError:
    print("Installing requests...", file=sys.stderr)
    os.system(f"{sys.executable} -m pip install requests --break-system-packages -q")
    import requests

try:
    import pandas as pd
except ImportError:
    print("Installing pandas...", file=sys.stderr)
    os.system(f"{sys.executable} -m pip install pandas --break-system-packages -q")
    import pandas as pd


FRED_BASE_URL = "https://api.stlouisfed.org/fred"


def get_api_key(provided_key=None):
    """Resolve API key from argument, env var, or fail with instructions."""
    key = provided_key or os.environ.get("FRED_API_KEY")
    if not key:
        print(
            "ERROR: No FRED API key provided.\n"
            "Set the FRED_API_KEY environment variable or pass --api-key.\n"
            "Get a free key at: https://fred.stlouisfed.org/docs/api/api_key.html",
            file=sys.stderr,
        )
        sys.exit(1)
    return key


def fetch_series(api_key, series_id, start_date=None, end_date=None, units=None):
    """Fetch a single FRED series and return as a dict with metadata + observations."""
    # Get series info
    info_url = f"{FRED_BASE_URL}/series"
    info_params = {"series_id": series_id, "api_key": api_key, "file_type": "json"}
    info_resp = requests.get(info_url, params=info_params, timeout=30)
    info_resp.raise_for_status()
    info_data = info_resp.json()

    series_info = info_data.get("seriess", [{}])[0] if info_data.get("seriess") else {}

    # Get observations
    obs_url = f"{FRED_BASE_URL}/series/observations"
    obs_params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "sort_order": "asc",
    }
    if start_date:
        obs_params["observation_start"] = start_date
    if end_date:
        obs_params["observation_end"] = end_date
    if units:
        obs_params["units"] = units  # lin, chg, ch1, pch, pc1, pca, cch, cca, log

    obs_resp = requests.get(obs_url, params=obs_params, timeout=30)
    obs_resp.raise_for_status()
    obs_data = obs_resp.json()

    observations = []
    for obs in obs_data.get("observations", []):
        val = obs.get("value", ".")
        observations.append({
            "date": obs["date"],
            "value": float(val) if val != "." else None,
        })

    return {
        "series_id": series_id,
        "title": series_info.get("title", series_id),
        "units": series_info.get("units", ""),
        "requested_units": units or "lin",
        "frequency": series_info.get("frequency", ""),
        "seasonal_adjustment": series_info.get("seasonal_adjustment", ""),
        "last_updated": series_info.get("last_updated", ""),
        "notes": series_info.get("notes", "")[:500],  # Truncate long notes
        "observation_count": len(observations),
        "observations": observations,
    }


def search_series(api_key, search_text, limit=20):
    """Search FRED for series matching the query."""
    url = f"{FRED_BASE_URL}/series/search"
    params = {
        "search_text": search_text,
        "api_key": api_key,
        "file_type": "json",
        "limit": limit,
        "order_by": "popularity",
        "sort_order": "desc",
    }
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results = []
    for s in data.get("seriess", []):
        results.append({
            "series_id": s["id"],
            "title": s.get("title", ""),
            "units": s.get("units", ""),
            "frequency": s.get("frequency", ""),
            "seasonal_adjustment": s.get("seasonal_adjustment", ""),
            "popularity": s.get("popularity", 0),
            "last_updated": s.get("last_updated", ""),
        })

    return {"query": search_text, "count": len(results), "results": results}


def get_latest_value(api_key, series_id):
    """Get just the most recent observation for a series."""
    url = f"{FRED_BASE_URL}/series/observations"
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "sort_order": "desc",
        "limit": 1,
    }
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    obs = data.get("observations", [])
    if obs and obs[0].get("value", ".") != ".":
        return {"series_id": series_id, "date": obs[0]["date"], "value": float(obs[0]["value"])}
    return {"series_id": series_id, "date": None, "value": None}


def main():
    parser = argparse.ArgumentParser(description="Fetch data from FRED API")
    parser.add_argument("--api-key", help="FRED API key (or set FRED_API_KEY env var)")
    parser.add_argument("--series", nargs="+", help="FRED series IDs to fetch")
    parser.add_argument("--search", help="Search FRED for series matching this query")
    parser.add_argument("--latest", nargs="+", help="Get latest value for these series IDs")
    parser.add_argument("--start-date", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", help="End date (YYYY-MM-DD)")
    parser.add_argument(
        "--units",
        choices=["lin", "chg", "ch1", "pch", "pc1", "pca", "cch", "cca", "log"],
        help="Data transformation: lin=levels, pch=percent change, pca=percent change (annualized), etc.",
    )
    parser.add_argument("--format", choices=["json", "csv"], default="json", help="Output format")
    parser.add_argument("--output", required=True, help="Output file path")

    args = parser.parse_args()
    api_key = get_api_key(args.api_key)

    if args.search:
        result = search_series(api_key, args.search)
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Search results saved to {args.output} ({result['count']} series found)")
        return

    if args.latest:
        results = []
        for sid in args.latest:
            try:
                results.append(get_latest_value(api_key, sid))
                print(f"  Fetched latest {sid}: {results[-1]['value']} ({results[-1]['date']})")
            except Exception as e:
                print(f"  Warning: Failed to fetch {sid}: {e}", file=sys.stderr)
                results.append({"series_id": sid, "date": None, "value": None, "error": str(e)})

        with open(args.output, "w") as f:
            json.dump({"latest_values": results}, f, indent=2)
        print(f"\nLatest values saved to {args.output}")
        return

    if not args.series:
        parser.error("Provide --series, --search, or --latest")

    # Default to 5 years of history if no start date
    if not args.start_date:
        args.start_date = (datetime.now() - timedelta(days=5 * 365)).strftime("%Y-%m-%d")

    all_data = {"fetched_at": datetime.now().isoformat(), "series": {}}
    for sid in args.series:
        try:
            print(f"  Fetching {sid}...", file=sys.stderr)
            data = fetch_series(api_key, sid, args.start_date, args.end_date, args.units)
            all_data["series"][sid] = data
            latest = data["observations"][-1] if data["observations"] else {"date": "N/A", "value": "N/A"}
            print(f"    {data['title']}: {data['observation_count']} observations, latest={latest['value']} ({latest['date']})")
        except Exception as e:
            print(f"    Warning: Failed to fetch {sid}: {e}", file=sys.stderr)
            all_data["series"][sid] = {"series_id": sid, "error": str(e)}

    if args.format == "csv":
        # Build a combined DataFrame
        frames = {}
        for sid, sdata in all_data["series"].items():
            if "observations" in sdata:
                df = pd.DataFrame(sdata["observations"])
                df["date"] = pd.to_datetime(df["date"])
                df = df.set_index("date")
                frames[sid] = df["value"]
        if frames:
            combined = pd.DataFrame(frames)
            combined.to_csv(args.output)
            print(f"\nCSV data saved to {args.output}")
        else:
            print("No data to write to CSV", file=sys.stderr)
    else:
        with open(args.output, "w") as f:
            json.dump(all_data, f, indent=2)
        print(f"\nJSON data saved to {args.output}")


if __name__ == "__main__":
    main()
