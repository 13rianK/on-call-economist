# Economists' Playbook

A reference guide for the on-call economist skill. Three sections:

1. **Analytical Conversation Flows** — step-by-step progressions for the most common deep-dive questions
2. **The Policy Spectrum** — named economists, their schools, and their current views
3. **Analytical Tool Selection Guide** — when to reach for which script

---

## Part I: Analytical Conversation Flows

These are curated workflows for the most common economic analysis requests.
Each begins with the headline question and shows how to layer in analytical depth.

---

### Flow 1: Recession Risk Assessment

**Trigger phrases:** "are we heading into a recession?", "how worried should I be about a downturn?", "what's the recession probability?", "how does the yield curve look?"

**Step-by-step progression:**

**Layer 1 — Headline indicator check (2 minutes)**
- Fetch UNRATE, GDP growth (GDPC1), initial jobless claims (ICSA)
- Run `nowcast_tracker.py` for current-quarter tracking estimate
- Verdict: Is growth positive? Is unemployment below 5%? → If both yes, no immediate recession signal

**Layer 2 — Leading indicators (5 minutes)**
- Fetch T10Y2Y (10Y-2Y spread) and T10Y3M (10Y-3M spread)
- Fetch USSLIND (Conference Board Leading Index)
- Check if yield curve is inverted — historically precedes recession by 12-18 months
- Check if LEI has been declining for 3+ consecutive months (Conference Board's indicator)

**Layer 3 — Credit and financial conditions (5 minutes)**
- Run `market_indicators.py` for HYG and LQD (credit spread proxies), VIX
- Widening credit spreads (HYG falling relative to trend) = corporate stress
- VIX above 25 sustained = elevated uncertainty often preceding slowdowns
- Check STLFSI4 on FRED: St. Louis Financial Stress Index

**Layer 4 — Acceleration analysis (optional deep dive)**
- Run `ts_analysis.py --analysis acceleration --series PAYEMS` (payrolls)
- Run `ts_analysis.py --analysis acceleration --series UNRATE`
- Is job creation *decelerating* (fewer jobs per month vs. prior trend)?
- Is unemployment *accelerating* upward?

**Layer 5 — Historical comparisons**
- Compare current conditions to: 2001, 2007-08, 2019, and 2020
- The Sahm Rule: if unemployment rises ≥ 0.5pp from its 12-month low, recession has likely started
  - Series: SAHMREALTIME on FRED

**Recession scorecard format:**
| Indicator | Signal | Threshold | Status |
|-----------|--------|-----------|--------|
| Yield curve (T10Y2Y) | [current spread] | < 0% = warning | |
| LEI 3-month trend | [direction] | 3+ months declining = warning | |
| Sahm Rule | [current value] | > 0.5% = recession started | |
| Initial claims | [level] | > 300k/week = elevated | |
| VIX | [level] | > 25 sustained = elevated stress | |
| GDPNow | [estimate] | < 1% = near-stall | |

---

### Flow 2: Inflation Deep-Dive

**Trigger phrases:** "is inflation coming down?", "is this inflation structural or cyclical?", "what's driving inflation?", "where does the Fed's preferred inflation measure stand?", "is this the 1970s?", "stagflation"

**Step-by-step progression:**

**Layer 1 — The four inflation measures**
- CPIAUCSL: Headline CPI (all items, seasonally adjusted)
- CPILFESL: Core CPI (ex food & energy — what's really sticky)
- PCEPILFE: Core PCE (Fed's preferred measure — smoother, includes substitution effects)
- MEDCPIM158SFRBCLE: Cleveland Fed Median CPI (best measure of "underlying" inflation)

Key relationships:
- CPI runs ~0.3-0.5pp *above* PCE structurally — same data, different weights
- Food and energy create the CPI vs core gap
- Housing (shelter) is the stickiest component — lags actual rents by 12+ months

**Layer 2 — Decomposition into drivers**
- Goods inflation: T-shirt prices, used cars, commodities → typically volatile, supply chain driven
- Services inflation: medical, housing, financial services → sticky, wage-driven
- Housing: CUSR0000SEHA (CPI shelter) — large weight, slow-moving
- Real-time alternative: Zillow Observed Rent Index (available via their website, not FRED)

**Layer 3 — HP filter: structural vs. cyclical (ts_analysis.py)**
```bash
python ts_analysis.py --data /tmp/fred.json --analysis trend --series CPILFESL \
  --output /tmp/inflation_trend.json --chart /tmp/inflation_trend.png
```

Interpretation guide:
- If cycle component is large and negative: inflation is running *below* its structural trend → likely to revert upward
- If cycle component is large and positive: inflation is running *above* trend → likely to revert downward (this was 2021-2022)
- If trend itself is moving up: structural inflation problem (this is the "un-anchored expectations" scenario)
- If trend is flat but cycle elevated: cyclical, should resolve with policy tightening

**Layer 4 — Inflation expectations (crucial for policy)**
- T10YIE: 10-year breakeven inflation (what the bond market expects)
- MICH: University of Michigan 1-year inflation expectations (consumer sentiment)
- Key question: Are expectations *anchored* near 2%? Or are they drifting up?
  - If drifting up: Fed must act aggressively (1970s risk)
  - If anchored: Fed has credibility, inflation likely resolves

**Layer 5 — The Fed's framework**
- Fed targets 2% *average* PCE (FAIT: Flexible Average Inflation Targeting, adopted 2020)
- "Averaging" means they allow above-2% for a period if they previously ran below
- With CPILFESL above 3%, the averaging framework is moot — they just want to get back to 2%

**Structural vs. Cyclical verdict framework:**

| Evidence for STRUCTURAL | Evidence for CYCLICAL |
|--------------------------|----------------------|
| HP trend itself rising | Large positive gap, flat trend |
| Expectations drifting up | Expectations anchored |
| Wage growth above productivity | Supply chain normalization underway |
| Services inflation accelerating | Goods deflation offsetting services |

---

### Flow 3: Fed Policy Analysis

**Trigger phrases:** "what will the Fed do?", "when will they cut rates?", "hawks vs. doves", "is the Fed behind the curve?", "what's the neutral rate?"

**Step-by-step progression:**

**Layer 1 — Where the Fed is now**
- Current federal funds rate: fetch DFF from FRED
- Fed's own forecast: run web search for latest "SEP" (Summary of Economic Projections)
- Market pricing: web search for "CME FedWatch" to see futures-implied probability

**Layer 2 — The dual mandate scorecard**
- Price stability: Core PCE vs. 2% target (PCEPILFE)
- Maximum employment: Unemployment vs. NAIRU (NROU — CBO's natural rate estimate)
- Key tension: If both mandates are out of whack in opposite directions, the Fed is paralyzed

**Layer 3 — The Taylor Rule (simplified)**
The Taylor Rule offers a quantitative baseline for where the fed funds rate "should" be:
```
Fed Funds Rate ≈ r* + π + 0.5(π - π*) + 0.5(y - y*)
```
Where:
- r* = neutral real rate (~0.5% to 1% by most estimates)
- π = current inflation (core PCE)
- π* = inflation target (2%)
- y - y* = output gap (actual minus potential GDP)

Simple approximation: If core PCE is 3% and unemployment is at NAIRU → Taylor Rule suggests ~4-5%
Compare to where the fed funds rate actually is to assess if policy is "tight," "neutral," or "loose."

**Layer 4 — Reading Fed communication**
- FOMC statement: look for changes in "patient," "data-dependent," "gradual" language
- Dot plot: each dot = one official's rate forecast; "median dot" = the committee's central view
- Minutes (published 3 weeks after meeting): most candid language about debates
- Chair press conference: forward guidance in Q&A often more informative than prepared remarks

**Layer 5 — Current hawk/dove spectrum**
(See Part II below for updated profiles)

Key voting structure:
- FOMC = Board of Governors (7 voting, permanent) + NY Fed President (permanent) + 4 rotating regional presidents
- Board seats are permanent voters — know their views cold
- Regional presidents rotate — track who is voting in the current year

**Scenario tree:**
```
Is inflation near target (< 2.5% core PCE)?
├── YES: Is unemployment rising (> NAIRU + 0.3%)?
│   ├── YES → CUT rates (dovish wins)
│   └── NO → HOLD (neutral)
└── NO: Is unemployment still low (< NAIRU)?
    ├── YES → HOLD or HIKE (hawkish wins)
    └── NO → PARALYZED (stagflation — hardest case)
```

---

## Part II: The Policy Spectrum — Key Economists

### How to Read This Section

Economics is not a monolith. Major policy debates play out across ideological and methodological lines.
Below are frameworks and key figures that come up repeatedly in macro analysis.

**Important note on attribution:** Economic views evolve with data. The characterizations below reflect
general frameworks and public positions as of early 2026. Always web-search recent speeches/papers for
the most current views of specific individuals before attributing a position to them.

---

### The Fed Officials (as of early 2026)

**Jerome Powell — Fed Chair**
- Framework: Pragmatic centrist; follows the data, avoids ideological commitment
- Known for: "Transitory" pivot of 2021-22; aggressive hiking cycle 2022-23; current "patient" posture
- Typical language: "Data-dependent," "proceed carefully," "meeting by meeting"
- Policy lean: Genuinely balanced; tilts hawkish when inflation is clearly elevated

**Philip Jefferson — Vice Chair**
- Framework: Centrist with attention to labor market distributional effects
- Known for: Speeches on inclusive growth; careful on premature easing
- Policy lean: Moderate dove-to-center

**Christopher Waller — Fed Governor**
- Framework: Empirical, research-driven; former St. Louis Fed research director
- Known for: Willingness to publicly advocate for cutting rates when data supports it; 2024 speech calling for faster rate cuts
- Policy lean: Currently hawkish on inflation persistence; flexible when data shifts

**Austan Goolsbee — Chicago Fed President**
- Framework: Empirical labor economist; studied macroeconomics of inequality
- Known for: Articulate communicator; tends to emphasize inflation coming down faster than hawks expect
- Policy lean: Dove; argues for cutting sooner

**Neel Kashkari — Minneapolis Fed President**
- Framework: Has been a notable inflation hawk since 2021; former TARP architect under Obama
- Known for: Explicit about keeping rates high until inflation is convincingly controlled
- Policy lean: Hawk; skeptical of premature cuts

**Loretta Mester — Cleveland Fed President (retired 2024)**
- Framework: Research-focused; valued credibility and anchored expectations
- Successor: Beth Hammack took over Cleveland in 2024
- Policy lean was: Moderate hawk

**Raphael Bostic — Atlanta Fed President**
- Framework: Emphasizes economic development and distributional effects; public stance on inequality
- Known for: More patient than some on tightening; attentive to low-income workers
- Policy lean: Dove-to-center

---

### Academic and Research Economists You'll Hear Cited

**Janet Yellen (Treasury Secretary)**
- Framework: New Keynesian; chair of Fed 2014-2018
- Current focus: Fiscal policy (Inflation Reduction Act, CHIPS Act, trade policy)
- Historical position: Architect of forward guidance and accommodative post-2008 policy
- Policy lean: Moderate dove, pro-fiscal stimulus

**Ben Bernanke (former Fed Chair, 2023 Nobel Prize)**
- Framework: Monetarist-influenced Keynesian; expert on Great Depression; "helicopter money" Ben
- Legacy: QE as a policy tool; zero-lower-bound literature
- Current role: Policy advisor; Brookings Institution

**Lawrence Summers (Harvard)**
- Framework: Neoclassical synthesis; secular stagnation debate
- Known for: Predicted "persistent inflation" in 2021 when many dismissed it (was right); argued 2021 fiscal stimulus was too large
- Policy lean: Center; skeptical of premature rate cuts; argued 2023-24 that rates needed to stay high

**Jason Furman (Harvard, former CEA Chair)**
- Framework: New Keynesian with strong empirical grounding
- Known for: Nuanced take on inflation data; careful about rounding corners on progress
- Policy lean: Center-pragmatic; evidence-based rather than ideological

**Olivier Blanchard (MIT/PIIE, former IMF Chief Economist)**
- Framework: New Keynesian mainstream; influential on fiscal multipliers and debt sustainability
- Known for: Argued pre-COVID that high debt was fine at low rates; updated view as rates rose
- Policy lean: Center; has engaged seriously with both inflation hawks and doves

**Mohamed El-Erian (Allianz, former PIMCO)**
- Framework: Applied macro with markets focus; former IMF official
- Known for: "New Normal" thesis (post-2008 slower growth era); early 2021 inflation warnings
- Policy lean: Pragmatic; concerned about Fed falling behind; influential commentator

**Claudia Sahm (former Fed economist)**
- Framework: Applied macro with labor focus
- Known for: Sahm Rule for recession identification; advocates for countercyclical fiscal policy
- Policy lean: Progressive dove; emphasizes worker welfare and early intervention

**Nouriel Roubini ("Dr. Doom")**
- Framework: Global macro with historical focus
- Known for: Predicted 2008 crisis; persistent pessimist about debt sustainability
- Policy lean: Structural bear; useful for worst-case scenario framing but has cried wolf often

---

### Schools of Thought — Quick Reference

| School | Core belief | Policy prescription | Key figures |
|--------|-------------|---------------------|-------------|
| **New Keynesian** | Nominal rigidities + expectations drive cycles | Active monetary + fiscal stabilization | Blanchard, Summers, Yellen, most Fed staff |
| **Monetarist** | Money supply drives inflation long-run | Rules-based monetary policy, no discretion | Milton Friedman (historical), Waller (partly) |
| **Neo-Fisherian** | Higher rates = higher inflation long-run (Fisher effect) | Controversial; rate hikes self-defeating at ZLB | Cochrane, some Chicago academics |
| **MMT** | Sovereign currency issuers can't "run out" of money | Fiscal policy as primary stabilizer | Kelton, Wray; popular in progressive policy circles |
| **Supply-side** | Tax cuts + deregulation drive growth | Fiscal austerity on spending, not taxes | Heritage Foundation, Republican mainstream |
| **Behavioralist** | Bounded rationality + expectations | Nudge theory, communications-focused | Thaler, Shiller; influences Fed communication strategy |

---

## Part III: Analytical Tool Selection Guide

Use this to quickly decide which script to reach for.

### "Is this structural or cyclical?"
→ `ts_analysis.py --analysis trend`
- If HP trend is rising → structural shift
- If large positive/negative cycle gap → cyclical, should revert
- Best for: inflation, unemployment, GDP growth rate

### "Is this getting better or worse faster?"
→ `ts_analysis.py --analysis acceleration`
- Positive velocity + positive acceleration = things improving and speeding up
- Positive velocity + negative acceleration = improving but losing momentum (warning sign)
- Best for: payrolls, initial claims, PMIs, retail sales

### "Are these two things correlated right now?"
→ `ts_analysis.py --analysis correlation`
- Rolling 12-month window shows how correlation has evolved
- `fred_chart.py --chart-type heatmap` for visual snapshot
- Best for: unemployment vs. inflation (Phillips Curve), stocks vs. bonds, yields vs. equities

### "Is the current volatility unusual?"
→ `ts_analysis.py --analysis volatility`
- Tells you the percentile rank of current volatility vs. history
- Best for: VIX interpretation context, FX volatility, rate volatility

### "How are markets positioned?"
→ `market_indicators.py`
- Real-time: equities, yields, credit proxies, FX, VIX, commodities
- No API key needed

### "What's GDP tracking at right now?"
→ `nowcast_tracker.py`
- Atlanta Fed GDPNow + NY Fed Staff Nowcast
- Also: upcoming release calendar with `--calendar`

### "What happened to [series] over time?"
→ `fred_fetch.py` + `fred_chart.py`
- For all historical FRED data with recession shading
- Chart types: single, multi, yield-curve, bar, heatmap, scatter, dual

### "Walk me through the relationship between X and Y historically"
→ `fred_chart.py --chart-type scatter` for the cross-plot
→ `ts_analysis.py --analysis correlation` for rolling statistical relationship
→ Web search for academic literature on the mechanism

### "What would Summers / Goolsbee / Kashkari say about this?"
→ Web search their recent speeches + reference `economists_playbook.md` for their frameworks
→ Present multiple perspectives without taking sides

---

## Appendix: Key Economic Thresholds Quick Reference

| Indicator | Series | "Normal" | "Elevated" | "Alarm" |
|-----------|--------|----------|------------|---------|
| Unemployment | UNRATE | 3.5–4.5% | 4.5–6% | > 6% |
| Core PCE inflation | PCEPILFE | < 2.5% | 2.5–3.5% | > 3.5% |
| Fed funds rate | DFF | "Neutral" ~3–3.5% | Restrictive > 4% | Ultra-tight > 5% |
| Yield curve (10Y-2Y) | T10Y2Y | > +0.5% | 0 to +0.5% | Inverted (< 0%) |
| Initial claims | ICSA | < 230k/week | 230–300k | > 300k |
| VIX | ^VIX (yfinance) | < 18 | 18–28 | > 28 |
| GDPNow | (ATL Fed) | > 2.0% | 1–2% | < 1% |
| Sahm Rule | SAHMREALTIME | < 0.3% | 0.3–0.5% | > 0.5% |
| Financial Stress | STLFSI4 | < 0 | 0–1 | > 1 |
