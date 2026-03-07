# International Macro Series Guide
*Reference for on-call-economist — intl_macro.py*

This guide documents the international FRED series used by `intl_macro.py`, organized by country and category. All series are available through the St. Louis Fed FRED API at no cost.

---

## Country Coverage

| Code | Country | Region | Central Bank | FRED Prefix |
|------|---------|--------|--------------|-------------|
| US | United States | G7 | Federal Reserve | (standard) |
| EA | Euro Area | G7 | ECB | ECBDFR, CP0000EZ19... |
| DE | Germany | G7 | ECB (DE) | DEU..., IRLTLT01DE... |
| GB | United Kingdom | G7 | Bank of England | GBR..., BOEBR |
| JP | Japan | G7 | Bank of Japan | JPN..., IRSTCB01JP... |
| CA | Canada | G7 | Bank of Canada | CAN..., IRSTCB01CA... |
| AU | Australia | Other DM | RBA | AUS..., IRSTCB01AU... |
| CN | China | EM | PBOC | CHN..., IRSTCB01CN... |
| BR | Brazil | EM | BCB (Banco Central) | BRZ..., IRSTCB01BR... |
| MX | Mexico | EM | Banxico | MEX..., IRSTCB01MX... |

---

## Series by Country and Category

### United States (US)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `FEDFUNDS` | Federal Funds Effective Rate | Monthly | % |
| CPI | `CPIAUCSL` | Consumer Price Index, All Urban | Monthly | Index (1982=100) |
| Core CPI | `CPILFESL` | CPI Less Food & Energy | Monthly | Index (1982=100) |
| Unemployment | `UNRATE` | Unemployment Rate | Monthly | % |
| Real GDP | `GDPC1` | Real Gross Domestic Product | Quarterly | Billions $2017 |
| 10Y Yield | `DGS10` | 10-Year Treasury Constant Maturity | Daily/Monthly | % |
| FX | — | USD is the base currency | — | — |

**Notes:**
- CPIAUCSL and CPILFESL are index levels — compute YoY % change via `pct_change(12) * 100`
- GDPC1 is a level — compute QoQ annualized growth via `pct_change(1) * 4 * 100`
- FEDFUNDS is already in % (e.g., 5.33)

---

### Euro Area (EA)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `ECBDFR` | ECB Deposit Facility Rate | Monthly | % |
| CPI (HICP) | `CP0000EZ19M086NEST` | EA HICP All Items | Monthly | Index (2015=100) |
| Core CPI | `CPGRLE01EZM659N` | EA CPI Less Food & Energy (YoY %) | Monthly | YoY % |
| Unemployment | `LRHUTTTTEZM156S` | EA Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQEA19` | EA Real GDP (2015 prices) | Quarterly | Millions EUR |
| 10Y Yield | — | No single EA 10Y rate; use Germany (DE) | — | — |
| FX | `DEXUSEU` | USD/EUR Exchange Rate | Daily | USD per EUR |

**Notes:**
- ECB has three policy rates: Main Refinancing (MRO), Deposit Facility (DFR), Marginal Lending. DFR is the effective floor and most referenced.
- HICP (Harmonized Index of Consumer Prices) is the EA inflation target measure; ECB targets HICP < 2%
- Core CPI series `CPGRLE01EZM659N` is already in YoY % format — do NOT compute pct_change

---

### Germany (DE)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | — | Germany uses ECB rate | — | — |
| CPI | `DEUCPIALLMINMEI` | Germany CPI All Items | Monthly | Index (2015=100) |
| Core CPI | `CPGRLE01DEM659N` | Germany CPI Less Food & Energy (YoY %) | Monthly | YoY % |
| Unemployment | `LRHUTTTTDEM156S` | Germany Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQDE` | Germany Real GDP (2015 prices) | Quarterly | Millions EUR |
| 10Y Yield | `IRLTLT01DEM156N` | Germany 10Y Government Bond Yield | Monthly | % |
| FX | — | Germany uses EUR | — | — |

**Notes:**
- Germany 10Y Bund (`IRLTLT01DEM156N`) is the euro area's risk-free benchmark — the spread between other EA countries (Italy, Spain, Greece) and the Bund is the key sovereign risk indicator
- Germany CPI often diverges from EA HICP due to housing and service sector differences

---

### United Kingdom (GB)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `BOEBR` | Bank of England Bank Rate | Monthly | % |
| CPI | `GBRCPIALLMINMEI` | UK CPI All Items | Monthly | Index (2015=100) |
| Core CPI | `CPGRLE01GBM659N` | UK CPI Less Food & Energy (YoY %) | Monthly | YoY % |
| Unemployment | `LRHUTTTTGBM156S` | UK Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQGB` | UK Real GDP (2019 prices) | Quarterly | Millions GBP |
| 10Y Yield | `IRLTLT01GBM156N` | UK 10Y Gilt Yield | Monthly | % |
| FX | `DEXUSUK` | GBP/USD Exchange Rate | Daily | USD per GBP |

**Notes:**
- BoE targets CPI at exactly 2%; if inflation deviates by more than 1pp, the Governor must write an open letter to the Chancellor explaining why
- UK real GDP is often one of the most volatile G7 series given its services-heavy, trade-exposed structure

---

### Japan (JP)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01JPM156N` | Japan Short-Term Policy Rate | Monthly | % |
| CPI | `JPNCPIALLMINMEI` | Japan CPI All Items | Monthly | Index (2020=100) |
| Core CPI | `CPGRLE01JPM659N` | Japan CPI Less Food & Energy (YoY %) | Monthly | YoY % |
| Unemployment | `LRHUTTTTJPM156S` | Japan Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQJP` | Japan Real GDP (2015 prices) | Quarterly | Billions JPY |
| 10Y Yield | `IRLTLT01JPM156N` | Japan 10Y Government Bond Yield | Monthly | % |
| FX | `DEXJPUS` | JPY/USD Exchange Rate | Daily | JPY per USD |

**Notes:**
- Japan FX (`DEXJPUS`) is quoted as JPY per 1 USD — a **higher** number means a **weaker** yen. When charting against other FX pairs, invert or normalize.
- Bank of Japan's Yield Curve Control (YCC) policy targets the 10Y JGB yield near 0%; any move above the cap is significant news
- Japan CPI turning positive post-2022 is a major structural shift after decades of deflation — context is essential

---

### Canada (CA)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01CAM156N` | Canada Overnight Rate | Monthly | % |
| CPI | `CANCPIALLMINMEI` | Canada CPI All Items | Monthly | Index (2002=100) |
| Core CPI | `CPGRLE01CAM659N` | Canada CPI Less Food & Energy (YoY %) | Monthly | YoY % |
| Unemployment | `LRHUTTTTCAM156S` | Canada Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQCA` | Canada Real GDP (2012 prices) | Quarterly | Millions CAD |
| 10Y Yield | `IRLTLT01CAM156N` | Canada 10Y Government Bond Yield | Monthly | % |
| FX | `DEXCAUS` | CAD/USD Exchange Rate | Daily | CAD per USD |

**Notes:**
- Canada's economy is highly exposed to US macro via trade (75%+ of exports go to US) — Canadian macro often lags US by 1-2 quarters
- Bank of Canada often follows the Fed but has diverged significantly in 2024 (cut rates before the Fed)
- CAD (`DEXCAUS`) is quoted as CAD per USD — higher = weaker CAD

---

### Australia (AU)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01AUM156N` | Australia Cash Rate Target | Monthly | % |
| CPI | `AUSCPIALLMINMEI` | Australia CPI All Items | Monthly | Index (2017=100) |
| Core CPI | — | Not available in FRED | — | — |
| Unemployment | `LRHUTTTTAUM156S` | Australia Harmonized Unemployment Rate | Monthly | % |
| Real GDP | `CLVMNACSCAB1GQAU` | Australia Real GDP (2017 prices) | Quarterly | Millions AUD |
| 10Y Yield | `IRLTLT01AUM156N` | Australia 10Y Government Bond Yield | Monthly | % |
| FX | `DEXUSAL` | AUD/USD Exchange Rate | Daily | USD per AUD |

---

### China (CN)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01CNM156N` | China Short-Term Rate | Monthly | % |
| CPI | `CHNCPIALLMINMEI` | China CPI All Items | Monthly | Index (2015=100) |
| Core CPI | — | Not available in FRED | — | — |
| Unemployment | — | Official data unreliable / not in FRED | — | — |
| Real GDP | `CHNGDPNQDSMEI` | China Real GDP (Quarterly, OECD) | Quarterly | Index |
| 10Y Yield | — | Not available in FRED | — | — |
| FX | `DEXCHUS` | CNY/USD Exchange Rate | Daily | CNY per USD |

**Notes:**
- Chinese economic data should be interpreted carefully — GDP growth is heavily managed and subject to revision. OECD-sourced data (`CHNGDPNQDSMEI`) is more consistent than NBS figures.
- China CPI has been at or near deflation since 2023 — the opposite of western DM countries — which creates a unique policy environment
- PBOC policy operates through multiple instruments (MLF, LPR, reserve requirements) not easily captured by a single rate

---

### Brazil (BR)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01BRM156N` | Brazil Selic Rate | Monthly | % |
| CPI | `BRZCPIALLMINMEI` | Brazil CPI All Items | Monthly | Index (2020=100) |
| Core CPI | — | Not available in FRED | — | — |
| Unemployment | `LRHUTTTTBRM156S` | Brazil Harmonized Unemployment Rate | Monthly | % |
| Real GDP | — | Quarterly GDP not well-covered in FRED | — | — |
| 10Y Yield | — | Not in FRED | — | — |
| FX | `DEXBZUS` | BRL/USD Exchange Rate | Daily | BRL per USD |

**Notes:**
- Brazil Selic rate has been as high as 13.75% (2022-23), making it a high-yield destination for carry trades
- High real interest rates in Brazil reflect fiscal credibility concerns and inflation history
- BRL (`DEXBZUS`) is BRL per USD — higher = weaker BRL

---

### Mexico (MX)

| Category | FRED ID | Description | Frequency | Unit |
|----------|---------|-------------|-----------|------|
| Policy Rate | `IRSTCB01MXM156N` | Mexico Overnight Rate | Monthly | % |
| CPI | `MEXCPIALLMINMEI` | Mexico CPI All Items | Monthly | Index (2018=100) |
| Core CPI | — | Not available in FRED | — | — |
| Unemployment | `LRHUTTTTMXM156S` | Mexico Harmonized Unemployment Rate | Monthly | % |
| Real GDP | — | Not well-covered in FRED | — | — |
| 10Y Yield | — | Not in FRED | — | — |
| FX | `DEXMXUS` | MXN/USD Exchange Rate | Daily | MXN per USD |

---

## Predefined Comparison Groups

Use the `--group` flag with `intl_macro.py` to select a predefined set of countries:

| Group | Countries | Best for |
|-------|-----------|---------|
| `g7_rates` | US, EA, GB, JP, CA | Central bank policy rate comparison |
| `g7_inflation` | US, EA, DE, GB, JP, CA | Cross-country inflation debate |
| `g7_full` | US, EA, GB, JP, CA | Full G7 macro dashboard |
| `em_spotlight` | US, CN, BR, MX | Emerging market comparison vs US |
| `all` | All 10 countries | Full international overview |

---

## Key Analytical Frameworks for International Comparisons

### Policy Divergence (The Carry Trade Framework)
When central banks are at different points in their rate cycles, it creates opportunities (and risks) for carry trades — borrowing low in low-rate currencies (JPY historically) and investing in high-rate currencies (BRL, MXN). Key indicators:
- **Policy rate spread:** Difference between Fed Funds and ECB/BoJ/BoE rates
- **Implied policy path:** What forward rates are pricing for each central bank
- **Real interest rate:** Nominal rate minus CPI inflation (the true cost of capital)

**Watch:** Wide spreads → currency pressure on low-rate currencies; unwind risk if rates converge rapidly.

### Inflation Synchronization
Post-COVID, global inflation was synchronized across DM economies (all hit peaks in 2022). But the *speed* of disinflation has diverged:
- **Faster disinflation:** Countries with more services inflation (US, UK) vs. goods-led (EU)
- **Stickiest:** Services inflation tied to wage growth — look at core CPI ex-shelter for US comparability
- **Outlier:** Japan — entered its *first* sustained inflation episode in 30+ years; BoJ policy framework is inverted vs. all other G7 central banks

**Watch:** Diverging disinflation paths → different rate cycles → FX moves.

### Real GDP Cycle Position
Different G7 economies enter and exit slowdowns at different times:
- US: Strong post-COVID, soft landing candidate
- Euro Area (especially Germany): Weak manufacturing, energy shock hangover, near-recession 2023–24
- UK: Stagflation risk from persistent wage growth + weak productivity
- Japan: Recovering from deflation; structural growth challenges
- Canada: Closely tied to US cycle; housing market vulnerability

**Watch:** When US leads and others lag, USD typically strengthens.

### Exchange Rate Transmission
Exchange rates are both a symptom of macro divergence and a cause of inflation dynamics:
- **USD strengthening** → imported deflation for DM, EM debt stress (dollar-denominated debt)
- **JPY weakness** → Japan imported inflation (oil, LNG in USD) → pressures BoJ toward tightening
- **EUR weakness** → ECB more cautious about cutting (FX amplifies inflation)

Key FX pairs to watch:
- EUR/USD: Most traded pair; US-EA policy divergence gauge
- USD/JPY: BoJ policy signal; yen "carry trade" global risk indicator
- DXY (Dollar Index): Not in FRED directly, but DTWEXBGS (broad dollar index) is a proxy

---

## Interpretation Thresholds

### Policy Rates
| Level | Interpretation |
|-------|---------------|
| < 0% | Ultra-accommodative / negative rates (Japan history, ECB 2016-2022) |
| 0–1% | Near-zero / effectively accommodative |
| 1–3% | Mildly restrictive / neutral zone |
| 3–5% | Clearly restrictive |
| > 5% | Very restrictive / disinflationary pressure |
| > 10% | Emerging market stress / credibility crisis |

### CPI Inflation (YoY %)
| Level | Interpretation |
|-------|---------------|
| < 0% | Deflation — demand weakness or structural (Japan pre-2022) |
| 0–1% | Below target — central bank easing bias |
| 1–2% | Below target but tolerable |
| 2–3% | Near target — central bank neutral |
| 3–4% | Above target — tightening pressure |
| > 4% | Elevated — active tightening cycle warranted |
| > 8% | Crisis-level inflation — aggressive tightening required |

### Policy Rate vs. CPI (Real Rate)
| Real Rate (Nominal – CPI) | Signal |
|--------------------------|--------|
| > +2% | Clearly restrictive — disinflationary force |
| 0 to +2% | Mildly restrictive |
| -1% to 0% | Roughly neutral |
| < -2% | Accommodative — fuel for inflation persistence |

---

## FRED Series OECD Naming Conventions

Several series follow OECD Main Economic Indicators (MEI) naming:
- `LRHUTTTT[CC]M156S` — Harmonized unemployment rate (monthly, %)
- `IRSTCB01[CC]M156N` — Short-term interest rate (central bank policy, monthly, %)
- `IRLTLT01[CC]M156N` — Long-term government bond yield (10Y, monthly, %)
- `[CC]CPIALLMINMEI` — CPI All Items (monthly, index)
- `CPGRLE01[CC]M659N` — CPI Less Food & Energy (monthly, YoY %)
- `CLVMNACSCAB1GQ[CC]` — Real GDP (quarterly, national currency, 2015 prices)

Where `[CC]` is the ISO 3166-1 alpha-2 country code (DE, GB, JP, CA, AU, etc.)

---

## Script Usage Examples

```bash
# Full G7 comparison dashboard (requires FRED API key)
python intl_macro.py \
    --fetch \
    --api-key $FRED_API_KEY \
    --group g7_full \
    --compare dashboard \
    --chart /tmp/g7_dashboard.png \
    --output /tmp/intl_data.json

# Policy rates comparison (G7)
python intl_macro.py \
    --data /tmp/intl_data.json \
    --group g7_rates \
    --compare rates \
    --chart /tmp/g7_rates.png

# Inflation comparison
python intl_macro.py \
    --data /tmp/intl_data.json \
    --group g7_inflation \
    --compare inflation \
    --chart /tmp/g7_inflation.png

# EM vs US spotlight
python intl_macro.py \
    --data /tmp/intl_data.json \
    --group em_spotlight \
    --compare snapshot \
    --chart /tmp/em_snapshot.png

# Custom country selection
python intl_macro.py \
    --data /tmp/intl_data.json \
    --countries US EA JP \
    --compare rates \
    --chart /tmp/custom.png
```
