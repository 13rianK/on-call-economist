#!/usr/bin/env python3
"""
nowcast_tracker.py — Real-time GDP nowcast and economic data release calendar

Fetches:
  1. Atlanta Fed GDPNow current-quarter GDP estimate
  2. NY Fed Staff Nowcast (when available)
  3. BLS/BEA/Fed economic data release calendar for the next 30 days

Usage:
  python nowcast_tracker.py --output /tmp/nowcast.json
  python nowcast_tracker.py --calendar --output /tmp/calendar.json
  python nowcast_tracker.py --all --output /tmp/economic_calendar.json
"""

import argparse
import json
import sys
import os
import re
import subprocess
from datetime import datetime, timedelta, date


def install_deps():
    """Auto-install requests and beautifulsoup4 if not present."""
    try:
        import requests
        from bs4 import BeautifulSoup
    except ImportError:
        print("Installing required packages (requests, beautifulsoup4)...", file=sys.stderr)
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-q",
            "requests", "beautifulsoup4", "--break-system-packages"
        ])
        print("Done.", file=sys.stderr)


install_deps()

import requests
from bs4 import BeautifulSoup


# ── Atlanta Fed GDPNow ─────────────────────────────────────────────────────────

GDPNOW_URL = "https://www.atlantafed.org/cqer/research/gdpnow"


def fetch_gdpnow() -> dict:
    """
    Scrape the Atlanta Fed GDPNow page for the current quarter estimate.
    Returns dict with estimate, last_updated, quarter, and source_url.
    """
    result = {
        "source": "Atlanta Fed GDPNow",
        "source_url": GDPNOW_URL,
        "estimate": None,
        "quarter": None,
        "last_updated": None,
        "notes": None,
        "error": None,
    }

    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; EconBot/1.0; +https://github.com/on-call-economist)"
            )
        }
        resp = requests.get(GDPNOW_URL, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # Look for the GDPNow estimate — typically displayed prominently
        # Pattern: "X.X percent" near text like "GDPNow model estimate"
        text = soup.get_text(separator=" ", strip=True)

        # Try to extract the current estimate using regex patterns
        # Atlanta Fed typically formats as: "The GDPNow model estimate for real GDP growth
        # (seasonally adjusted annual rate) in the Xth quarter of 20XX is X.X percent..."
        patterns = [
            r"GDPNow model estimate[^.]*?is\s+([-\d.]+)\s*percent",
            r"nowcast[^.]*?is\s+([-\d.]+)\s*percent",
            r"GDP growth[^.]*?is\s+([-\d.]+)\s*percent",
            r"model estimate[^.]*?([-\d.]+)\s*percent",
        ]

        estimate = None
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                estimate = float(match.group(1))
                break

        if estimate is not None:
            result["estimate"] = estimate
            result["estimate_label"] = f"{estimate:+.1f}% annualized (SAAR)"

        # Try to extract the quarter
        quarter_patterns = [
            r"(first|second|third|fourth)\s+quarter\s+of\s+(\d{4})",
            r"Q([1-4])\s+(\d{4})",
            r"(\d{4})[:\s]+Q([1-4])",
        ]
        for pattern in quarter_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) == 2:
                    # Convert "first/second/third/fourth" to Q1/Q2/Q3/Q4
                    q_map = {"first": "Q1", "second": "Q2", "third": "Q3", "fourth": "Q4"}
                    q = q_map.get(groups[0].lower(), groups[0])
                    year = groups[1]
                    result["quarter"] = f"{year} {q}"
                    break

        # Try to extract last updated date
        date_pattern = r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}"
        dates_found = re.findall(date_pattern, text, re.IGNORECASE)
        # The dates on this page typically include the last update date
        # Look for it near the estimate
        date_matches = re.findall(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})",
            text, re.IGNORECASE
        )
        if date_matches:
            # Use the most recent date found
            parsed_dates = []
            for month, day, year in date_matches:
                try:
                    d = datetime.strptime(f"{month} {day} {year}", "%B %d %Y")
                    parsed_dates.append(d)
                except ValueError:
                    pass
            if parsed_dates:
                latest_date = max(parsed_dates)
                result["last_updated"] = latest_date.strftime("%Y-%m-%d")

        if estimate is None:
            # Fall back: look for any percentage near "GDP"
            gdp_section = ""
            for line in text.split("."):
                if "GDP" in line.upper() and "percent" in line.lower():
                    gdp_section += line + ". "
            result["notes"] = (
                "Could not automatically parse estimate — check source URL. "
                f"Relevant text snippet: {gdp_section[:300]}"
            )

    except requests.exceptions.RequestException as e:
        result["error"] = f"Network error: {str(e)}"
    except Exception as e:
        result["error"] = f"Parse error: {str(e)}"

    return result


# ── NY Fed Nowcast ─────────────────────────────────────────────────────────────

NYFED_NOWCAST_URL = "https://www.newyorkfed.org/research/policy/nowcast"


def fetch_nyfed_nowcast() -> dict:
    """
    Attempt to fetch the NY Fed Staff GDP Nowcast.
    Returns structured dict with current and next quarter estimates.
    """
    result = {
        "source": "NY Fed Staff GDP Nowcast",
        "source_url": NYFED_NOWCAST_URL,
        "current_quarter_estimate": None,
        "next_quarter_estimate": None,
        "last_updated": None,
        "error": None,
    }

    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; EconBot/1.0)"
            )
        }
        resp = requests.get(NYFED_NOWCAST_URL, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(separator=" ", strip=True)

        # NY Fed format typically shows two quarterly estimates
        patterns = [
            r"nowcast\s+for\s+.*?growth[^.]*?is\s+([-\d.]+)\s*percent",
            r"([-\d.]+)\s*percent.*?annualized",
            r"Q[1-4]\s+\d{4}[^.]*?([-\d.]+)\s*percent",
        ]

        estimates = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            estimates.extend([float(m) for m in matches if m])

        # Filter to reasonable GDP range (-10% to +15%)
        estimates = [e for e in estimates if -10 < e < 15]

        if len(estimates) >= 1:
            result["current_quarter_estimate"] = estimates[0]
        if len(estimates) >= 2:
            result["next_quarter_estimate"] = estimates[1]

        # Extract update date
        date_match = re.search(
            r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})",
            text, re.IGNORECASE
        )
        if date_match:
            try:
                d = datetime.strptime(
                    f"{date_match.group(1)} {date_match.group(2)} {date_match.group(3)}",
                    "%B %d %Y"
                )
                result["last_updated"] = d.strftime("%Y-%m-%d")
            except ValueError:
                pass

        if not estimates:
            result["error"] = "Could not parse estimate from NY Fed page"

    except requests.exceptions.RequestException as e:
        result["error"] = f"Network error: {str(e)}"
    except Exception as e:
        result["error"] = f"Parse error: {str(e)}"

    return result


# ── Economic Release Calendar ──────────────────────────────────────────────────

# Hardcoded release schedule knowledge (supplemented with web fetch for exact dates)
# These are approximate schedules — exact dates come from agency websites

RELEASE_SCHEDULE_KNOWLEDGE = {
    "Employment Situation (Jobs Report)": {
        "agency": "BLS",
        "typical_timing": "First Friday of every month",
        "series_ids": ["PAYEMS", "UNRATE", "CES0500000003"],
        "market_impact": "VERY HIGH — most market-moving data release",
        "url": "https://www.bls.gov/news.release/empsit.toc.htm",
    },
    "Consumer Price Index (CPI)": {
        "agency": "BLS",
        "typical_timing": "~10th-15th of the month (for prior month)",
        "series_ids": ["CPIAUCSL", "CPILFESL"],
        "market_impact": "VERY HIGH — key inflation measure",
        "url": "https://www.bls.gov/news.release/cpi.toc.htm",
    },
    "Producer Price Index (PPI)": {
        "agency": "BLS",
        "typical_timing": "~12th-16th of the month",
        "series_ids": ["PPIFIS"],
        "market_impact": "HIGH — upstream inflation signal",
        "url": "https://www.bls.gov/news.release/ppi.toc.htm",
    },
    "PCE Price Index": {
        "agency": "BEA",
        "typical_timing": "Last week of the month (for prior month)",
        "series_ids": ["PCEPILFE", "PCEPI"],
        "market_impact": "VERY HIGH — Fed's preferred inflation measure",
        "url": "https://www.bea.gov/data/personal-consumption-expenditures-price-index",
    },
    "GDP (Advance Estimate)": {
        "agency": "BEA",
        "typical_timing": "Last week of January, April, July, October (first estimate)",
        "series_ids": ["GDPC1", "A191RL1Q225SBEA"],
        "market_impact": "VERY HIGH — headline growth measure",
        "url": "https://www.bea.gov/news/schedule",
    },
    "JOLTS (Job Openings)": {
        "agency": "BLS",
        "typical_timing": "~1st week of each month (for 2 months prior)",
        "series_ids": ["JTSJOL", "JTSQUR"],
        "market_impact": "HIGH — labor market health signal",
        "url": "https://www.bls.gov/jlt/",
    },
    "Retail Sales": {
        "agency": "Census Bureau",
        "typical_timing": "~15th of the month",
        "series_ids": ["RSAFS"],
        "market_impact": "HIGH — consumer spending proxy",
        "url": "https://www.census.gov/retail/index.html",
    },
    "Initial Jobless Claims": {
        "agency": "DOL",
        "typical_timing": "Every Thursday (for prior week)",
        "series_ids": ["ICSA"],
        "market_impact": "MODERATE — weekly labor market indicator",
        "url": "https://www.dol.gov/ui/data.pdf",
    },
    "FOMC Meeting": {
        "agency": "Federal Reserve",
        "typical_timing": "8 times per year (roughly every 6 weeks)",
        "series_ids": ["FEDFUNDS", "DFF"],
        "market_impact": "EXTREME — rate decision + statement + press conference",
        "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
    },
    "ISM Manufacturing PMI": {
        "agency": "ISM",
        "typical_timing": "First business day of the month",
        "series_ids": [],
        "market_impact": "HIGH — leading indicator for manufacturing",
        "url": "https://www.ismworld.org/supply-management-news-and-reports/reports/ism-report-on-business/",
    },
    "ISM Services PMI": {
        "agency": "ISM",
        "typical_timing": "3rd-5th business day of the month",
        "series_ids": [],
        "market_impact": "HIGH — leading indicator for services sector",
        "url": "https://www.ismworld.org/supply-management-news-and-reports/reports/ism-report-on-business/services/",
    },
    "Consumer Sentiment (U of Michigan)": {
        "agency": "U of Michigan",
        "typical_timing": "Preliminary: 2nd Friday; Final: 4th Friday",
        "series_ids": ["UMCSENT"],
        "market_impact": "MODERATE — consumer mood and inflation expectations",
        "url": "http://www.sca.isr.umich.edu/",
    },
    "Housing Starts & Building Permits": {
        "agency": "Census/HUD",
        "typical_timing": "~16th-18th of the month",
        "series_ids": ["HOUST", "PERMIT"],
        "market_impact": "MODERATE — housing sector health",
        "url": "https://www.census.gov/construction/nrc/index.html",
    },
    "Trade Balance": {
        "agency": "BEA/Census",
        "typical_timing": "~5th week of the month (2 months lag)",
        "series_ids": ["BOPGSTB"],
        "market_impact": "MODERATE — trade deficit/surplus",
        "url": "https://www.bea.gov/news/schedule",
    },
    "Durable Goods Orders": {
        "agency": "Census Bureau",
        "typical_timing": "~25th-28th of the month",
        "series_ids": [],
        "market_impact": "MODERATE-HIGH — business investment signal",
        "url": "https://www.census.gov/manufacturing/m3/index.html",
    },
}


def fetch_fomc_calendar() -> list:
    """
    Fetch the FOMC meeting calendar from the Federal Reserve website.
    Returns list of upcoming meeting dates.
    """
    meetings = []
    try:
        url = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
        headers = {"User-Agent": "Mozilla/5.0 (compatible; EconBot/1.0)"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(separator=" ", strip=True)

        # Look for date patterns like "January 28-29" or "March 18-19"
        month_names = (
            "January|February|March|April|May|June|"
            "July|August|September|October|November|December"
        )
        pattern = rf"({month_names})\s+(\d{{1,2}})[–\-](\d{{1,2}})"
        matches = re.findall(pattern, text)

        current_year = datetime.now().year
        today = date.today()

        for month, start_day, end_day in matches:
            try:
                start_date = datetime.strptime(
                    f"{month} {start_day} {current_year}", "%B %d %Y"
                ).date()
                end_date = datetime.strptime(
                    f"{month} {end_day} {current_year}", "%B %d %Y"
                ).date()

                # Include future meetings and very recent ones (within 7 days)
                if end_date >= today - timedelta(days=7):
                    meetings.append({
                        "event": "FOMC Meeting",
                        "start_date": start_date.strftime("%Y-%m-%d"),
                        "end_date": end_date.strftime("%Y-%m-%d"),
                        "agency": "Federal Reserve",
                        "market_impact": "EXTREME",
                        "notes": "Rate decision + statement released on final day; press conference follows",
                    })
            except ValueError:
                continue

    except Exception as e:
        # Fallback: hardcode known 2026 FOMC dates
        meetings = [
            {"event": "FOMC Meeting", "start_date": "2026-01-27", "end_date": "2026-01-28", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-03-17", "end_date": "2026-03-18", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-04-28", "end_date": "2026-04-29", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-06-09", "end_date": "2026-06-10", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-07-28", "end_date": "2026-07-29", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-09-15", "end_date": "2026-09-16", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-10-27", "end_date": "2026-10-28", "agency": "Federal Reserve", "market_impact": "EXTREME"},
            {"event": "FOMC Meeting", "start_date": "2026-12-15", "end_date": "2026-12-16", "agency": "Federal Reserve", "market_impact": "EXTREME"},
        ]
        today = date.today()
        meetings = [m for m in meetings if m["end_date"] >= today.strftime("%Y-%m-%d")]

    return meetings


def get_upcoming_releases(days_ahead: int = 30) -> list:
    """
    Generate an upcoming release calendar for the next N days
    using release schedule knowledge + dynamic date calculation.
    """
    today = date.today()
    horizon = today + timedelta(days=days_ahead)

    calendar = []

    # Add FOMC meetings
    fomc_meetings = fetch_fomc_calendar()
    for meeting in fomc_meetings:
        meeting_date = datetime.strptime(meeting["end_date"], "%Y-%m-%d").date()
        if today <= meeting_date <= horizon:
            calendar.append({
                "date": meeting["end_date"],
                "event": "FOMC Meeting (Rate Decision)",
                "agency": "Federal Reserve",
                "market_impact": "EXTREME",
                "series_ids": ["FEDFUNDS", "DFF"],
                "notes": "Rate decision + statement released; press conference follows",
                "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
            })

    # Add weekly releases (jobless claims - every Thursday)
    current = today
    while current <= horizon:
        if current.weekday() == 3:  # Thursday
            calendar.append({
                "date": current.strftime("%Y-%m-%d"),
                "event": "Initial Jobless Claims",
                "agency": "DOL/BLS",
                "market_impact": "MODERATE",
                "series_ids": ["ICSA", "CCSA"],
                "notes": "Weekly, covers prior week. Watch for sustained moves above 250K.",
                "url": "https://www.dol.gov/ui/data.pdf",
            })
        current += timedelta(days=1)

    # Add a structured note about what's typically in the next 30 days
    # based on current month position
    day_of_month = today.day
    month = today.month
    year = today.year

    def next_month_date(day):
        if month == 12:
            return date(year + 1, 1, min(day, 28))
        return date(year, month + 1, min(day, 28))

    def this_month_date(day):
        return date(year, month, min(day, 28))

    def upcoming(target_date):
        return today <= target_date <= horizon

    # CPI (~13th of month)
    cpi_date = this_month_date(13) if day_of_month < 13 else next_month_date(13)
    if upcoming(cpi_date):
        calendar.append({
            "date": cpi_date.strftime("%Y-%m-%d"),
            "event": "Consumer Price Index (CPI)",
            "agency": "BLS",
            "market_impact": "VERY HIGH",
            "series_ids": ["CPIAUCSL", "CPILFESL"],
            "notes": "Headline + Core CPI. Core >3% would rattle markets.",
            "url": "https://www.bls.gov/news.release/cpi.toc.htm",
        })

    # PPI (~14th of month)
    ppi_date = this_month_date(14) if day_of_month < 14 else next_month_date(14)
    if upcoming(ppi_date):
        calendar.append({
            "date": ppi_date.strftime("%Y-%m-%d"),
            "event": "Producer Price Index (PPI)",
            "agency": "BLS",
            "market_impact": "HIGH",
            "series_ids": ["PPIFIS"],
            "notes": "PPI leads CPI by ~1-2 months. Good early inflation signal.",
            "url": "https://www.bls.gov/news.release/ppi.toc.htm",
        })

    # Jobs report (first Friday of month)
    # Find next first Friday
    def next_first_friday(from_date):
        d = from_date.replace(day=1)
        while d.weekday() != 4:  # 4 = Friday
            d += timedelta(days=1)
        if d < from_date:
            # Move to next month
            if d.month == 12:
                d = date(d.year + 1, 1, 1)
            else:
                d = date(d.year, d.month + 1, 1)
            while d.weekday() != 4:
                d += timedelta(days=1)
        return d

    jobs_date = next_first_friday(today)
    if upcoming(jobs_date):
        calendar.append({
            "date": jobs_date.strftime("%Y-%m-%d"),
            "event": "Employment Situation (Jobs Report)",
            "agency": "BLS",
            "market_impact": "VERY HIGH",
            "series_ids": ["PAYEMS", "UNRATE", "CES0500000003"],
            "notes": "Headline nonfarm payrolls + unemployment rate. Most market-moving release.",
            "url": "https://www.bls.gov/news.release/empsit.toc.htm",
        })

    # Retail Sales (~15th)
    retail_date = this_month_date(15) if day_of_month < 15 else next_month_date(15)
    if upcoming(retail_date):
        calendar.append({
            "date": retail_date.strftime("%Y-%m-%d"),
            "event": "Retail Sales",
            "agency": "Census Bureau",
            "market_impact": "HIGH",
            "series_ids": ["RSAFS"],
            "notes": "Key consumer spending proxy. Control group feeds into GDP.",
            "url": "https://www.census.gov/retail/index.html",
        })

    # Housing Starts (~17th)
    housing_date = this_month_date(17) if day_of_month < 17 else next_month_date(17)
    if upcoming(housing_date):
        calendar.append({
            "date": housing_date.strftime("%Y-%m-%d"),
            "event": "Housing Starts & Building Permits",
            "agency": "Census/HUD",
            "market_impact": "MODERATE",
            "series_ids": ["HOUST", "PERMIT"],
            "notes": "Permits are forward-looking; starts are coincident.",
            "url": "https://www.census.gov/construction/nrc/index.html",
        })

    # JOLTS (~1st week of month for 2 months prior)
    jolts_date = this_month_date(4) if day_of_month < 4 else next_month_date(4)
    if upcoming(jolts_date):
        calendar.append({
            "date": jolts_date.strftime("%Y-%m-%d"),
            "event": "JOLTS Job Openings",
            "agency": "BLS",
            "market_impact": "HIGH",
            "series_ids": ["JTSJOL", "JTSQUR"],
            "notes": "Job openings, hires, quits. Quits rate = worker confidence.",
            "url": "https://www.bls.gov/jlt/",
        })

    # PCE (~last week of month)
    pce_date = this_month_date(28) if day_of_month < 28 else next_month_date(28)
    if upcoming(pce_date):
        calendar.append({
            "date": pce_date.strftime("%Y-%m-%d"),
            "event": "PCE Price Index (Personal Income & Outlays)",
            "agency": "BEA",
            "market_impact": "VERY HIGH",
            "series_ids": ["PCEPILFE", "PCEPI"],
            "notes": "Core PCE is the Fed's target (2%). Most important for monetary policy.",
            "url": "https://www.bea.gov/data/personal-consumption-expenditures-price-index",
        })

    # ISM Manufacturing (first business day)
    ism_mfg_date = this_month_date(2) if day_of_month < 2 else next_month_date(2)
    if upcoming(ism_mfg_date):
        calendar.append({
            "date": ism_mfg_date.strftime("%Y-%m-%d"),
            "event": "ISM Manufacturing PMI",
            "agency": "ISM",
            "market_impact": "HIGH",
            "series_ids": [],
            "notes": "Above 50 = expansion. New Orders sub-index leads by 1-2 months.",
            "url": "https://www.ismworld.org/",
        })

    # ISM Services (~3rd-5th business day)
    ism_svc_date = this_month_date(5) if day_of_month < 5 else next_month_date(5)
    if upcoming(ism_svc_date):
        calendar.append({
            "date": ism_svc_date.strftime("%Y-%m-%d"),
            "event": "ISM Services PMI",
            "agency": "ISM",
            "market_impact": "HIGH",
            "series_ids": [],
            "notes": "Services = 75% of US economy. Employment component matters for jobs picture.",
            "url": "https://www.ismworld.org/",
        })

    # Sort by date
    calendar.sort(key=lambda x: x["date"])

    return calendar


# ── Main ───────────────────────────────────────────────────────────────────────

def build_nowcast_output(include_calendar: bool = False, include_all: bool = False) -> dict:
    """Build the full nowcast + calendar output."""
    output = {
        "metadata": {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "description": "GDP nowcast estimates and upcoming economic data release calendar",
        }
    }

    if include_all or not include_calendar:
        print("Fetching Atlanta Fed GDPNow...", file=sys.stderr)
        output["gdpnow"] = fetch_gdpnow()

        print("Fetching NY Fed Nowcast...", file=sys.stderr)
        output["nyfed_nowcast"] = fetch_nyfed_nowcast()

        # Combine into summary
        atlf = output["gdpnow"]
        nyfed = output["nyfed_nowcast"]

        estimates = []
        if atlf.get("estimate") is not None:
            estimates.append({"source": "Atlanta Fed GDPNow", "estimate": atlf["estimate"]})
        if nyfed.get("current_quarter_estimate") is not None:
            estimates.append({"source": "NY Fed Staff Nowcast", "estimate": nyfed["current_quarter_estimate"]})

        if estimates:
            avg = sum(e["estimate"] for e in estimates) / len(estimates)
            output["summary"] = {
                "estimates": estimates,
                "average_estimate": round(avg, 2),
                "interpretation": interpret_gdp_nowcast(avg),
            }
        else:
            output["summary"] = {
                "estimates": [],
                "note": "Could not fetch live nowcast estimates. Check source URLs directly.",
                "atlanta_fed_url": GDPNOW_URL,
                "ny_fed_url": NYFED_NOWCAST_URL,
            }

    if include_calendar or include_all:
        print("Building economic release calendar (next 30 days)...", file=sys.stderr)
        output["upcoming_releases"] = get_upcoming_releases(days_ahead=30)
        output["release_schedule_reference"] = RELEASE_SCHEDULE_KNOWLEDGE

    return output


def interpret_gdp_nowcast(estimate: float) -> str:
    """Provide a brief interpretation of the GDP nowcast estimate."""
    if estimate >= 3.0:
        return f"{estimate:+.1f}% SAAR — Strong growth, well above trend (~2%)"
    elif estimate >= 2.0:
        return f"{estimate:+.1f}% SAAR — Solid growth, at or near trend"
    elif estimate >= 1.0:
        return f"{estimate:+.1f}% SAAR — Below-trend growth, some softening"
    elif estimate >= 0.0:
        return f"{estimate:+.1f}% SAAR — Near-stall speed, heightened recession risk"
    elif estimate >= -1.0:
        return f"{estimate:+.1f}% SAAR — Mild contraction, likely recession if sustained"
    else:
        return f"{estimate:+.1f}% SAAR — Significant contraction, recessionary conditions"


def print_summary(output: dict):
    """Print a human-readable summary to stderr."""
    print("\n── GDP NOWCAST ──────────────────────────────────────────", file=sys.stderr)

    summary = output.get("summary", {})
    if summary.get("estimates"):
        for est in summary["estimates"]:
            print(f"  {est['source']}: {est['estimate']:+.1f}% (annualized)", file=sys.stderr)
        print(f"  Average: {summary['average_estimate']:+.1f}%", file=sys.stderr)
        print(f"  → {summary.get('interpretation', '')}", file=sys.stderr)
    else:
        print("  Could not fetch live estimates — see source URLs", file=sys.stderr)

    releases = output.get("upcoming_releases", [])
    if releases:
        print(f"\n── UPCOMING RELEASES (next {len(releases)} events) ─────────────", file=sys.stderr)
        for event in releases[:10]:  # Show first 10
            impact = event.get("market_impact", "")
            print(f"  {event['date']} — {event['event']} [{impact}]", file=sys.stderr)
        if len(releases) > 10:
            print(f"  ... and {len(releases) - 10} more events", file=sys.stderr)

    print("─────────────────────────────────────────────────────────\n", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch GDP nowcast estimates and upcoming economic release calendar."
    )
    parser.add_argument(
        "--output", "-o",
        help="Path to write JSON output. If omitted, prints to stdout."
    )
    parser.add_argument(
        "--calendar", action="store_true",
        help="Include upcoming economic data release calendar (next 30 days)."
    )
    parser.add_argument(
        "--all", dest="all_data", action="store_true",
        help="Include both nowcast estimates and full calendar."
    )
    parser.add_argument(
        "--quiet", "-q", action="store_true",
        help="Suppress summary output to stderr."
    )
    args = parser.parse_args()

    output = build_nowcast_output(
        include_calendar=args.calendar,
        include_all=args.all_data,
    )

    if not args.quiet:
        print_summary(output)

    output_json = json.dumps(output, indent=2, default=str)

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w") as f:
            f.write(output_json)
        print(f"Nowcast data written to {args.output}", file=sys.stderr)
    else:
        print(output_json)


if __name__ == "__main__":
    main()
