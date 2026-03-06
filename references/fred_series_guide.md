# FRED Series Reference Guide

A curated catalog of the most important macroeconomic data series available through FRED.
Use this to quickly identify which series IDs to pull for a given topic.

## Table of Contents
1. Economic Growth (GDP)
2. Inflation & Prices
3. Labor Market
4. Interest Rates & Monetary Policy
5. Treasury & Yield Curve
6. Money Supply & Credit
7. Consumer & Business Sentiment
8. Housing
9. Trade & International
10. Financial Markets
11. Government Finance

---

## 1. Economic Growth (GDP)

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| GDP | Gross Domestic Product (nominal) | Quarterly | Billions $ |
| GDPC1 | Real Gross Domestic Product | Quarterly | Billions (chained 2017 $) |
| A191RL1Q225SBEA | Real GDP Growth Rate | Quarterly | Percent change (annualized) |
| GDPPOT | Real Potential GDP | Quarterly | Billions (chained 2017 $) |
| GDPDEF | GDP Implicit Price Deflator | Quarterly | Index (2017=100) |
| INDPRO | Industrial Production Index | Monthly | Index (2017=100) |
| RSAFS | Advance Retail Sales | Monthly | Millions $ |

**When to use:** Questions about economic growth, recession risk, GDP trends, output gaps.
The output gap (GDPC1 vs GDPPOT) is a key indicator for whether the economy is running
hot or cold relative to its potential.

## 2. Inflation & Prices

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| CPIAUCSL | Consumer Price Index (All Urban, All Items) | Monthly | Index (1982-84=100) |
| CPILFESL | Core CPI (Excluding Food & Energy) | Monthly | Index (1982-84=100) |
| PCEPI | PCE Price Index | Monthly | Index (2017=100) |
| PCEPILFE | Core PCE Price Index (Fed's preferred measure) | Monthly | Index (2017=100) |
| MEDCPIM158SFRBCLE | Median CPI (Cleveland Fed) | Monthly | Percent change |
| CPIUFDSL | CPI: Food | Monthly | Index |
| CPIENGSL | CPI: Energy | Monthly | Index |
| PPIFIS | Producer Price Index (Final Demand) | Monthly | Index |
| T10YIE | 10-Year Breakeven Inflation Rate | Daily | Percent |
| MICH | U of Michigan Inflation Expectations | Monthly | Percent |
| EXPINF1YR | 1-Year Expected Inflation (NY Fed) | Monthly | Percent |

**When to use:** Any question about inflation, cost of living, price levels, or purchasing
power. The Fed targets 2% on core PCE (PCEPILFE), so that's the most policy-relevant
measure. CPI gets more media attention. Breakeven rates (T10YIE) show what the bond
market expects for future inflation.

## 3. Labor Market

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| UNRATE | Civilian Unemployment Rate | Monthly | Percent |
| U6RATE | U-6 Unemployment (broad measure) | Monthly | Percent |
| PAYEMS | Total Nonfarm Payrolls | Monthly | Thousands |
| CIVPART | Labor Force Participation Rate | Monthly | Percent |
| CES0500000003 | Average Hourly Earnings (Private) | Monthly | $ per hour |
| AHETPI | Avg Hourly Earnings (Production Workers) | Monthly | $ per hour |
| ICSA | Initial Jobless Claims | Weekly | Number |
| CCSA | Continued Jobless Claims | Weekly | Number |
| JTSJOL | Job Openings (JOLTS) | Monthly | Thousands |
| JTSQUR | Quits Rate (JOLTS) | Monthly | Percent |
| NROU | Natural Rate of Unemployment (Long-Term) | Quarterly | Percent |
| LNS12300060 | Prime-Age Employment-Population Ratio (25-54) | Monthly | Percent |

**When to use:** Questions about the job market, wages, employment, labor shortages.
UNRATE is the headline, but U6RATE gives a broader picture (includes underemployed).
The quits rate (JTSQUR) is a leading indicator of worker confidence. Prime-age EPOP
(LNS12300060) cuts through demographic noise better than CIVPART.

## 4. Interest Rates & Monetary Policy

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| FEDFUNDS | Effective Federal Funds Rate | Monthly | Percent |
| DFF | Daily Federal Funds Rate | Daily | Percent |
| DFEDTARU | Fed Funds Target (Upper Bound) | Daily | Percent |
| DFEDTARL | Fed Funds Target (Lower Bound) | Daily | Percent |
| IORB | Interest on Reserve Balances | Daily | Percent |
| SOFR | Secured Overnight Financing Rate | Daily | Percent |
| DISCOUNT | Discount Window Primary Credit Rate | Weekly | Percent |
| WALCL | Fed Balance Sheet (Total Assets) | Weekly | Millions $ |

**When to use:** Questions about Fed policy, rate decisions, monetary tightening/easing,
quantitative tightening. FEDFUNDS is the key policy rate. WALCL tracks the balance
sheet — important for understanding QT/QE.

## 5. Treasury & Yield Curve

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| DGS1MO | 1-Month Treasury | Daily | Percent |
| DGS3MO | 3-Month Treasury | Daily | Percent |
| DGS6MO | 6-Month Treasury | Daily | Percent |
| DGS1 | 1-Year Treasury | Daily | Percent |
| DGS2 | 2-Year Treasury | Daily | Percent |
| DGS5 | 5-Year Treasury | Daily | Percent |
| DGS10 | 10-Year Treasury | Daily | Percent |
| DGS20 | 20-Year Treasury | Daily | Percent |
| DGS30 | 30-Year Treasury | Daily | Percent |
| T10Y2Y | 10Y minus 2Y Spread | Daily | Percent |
| T10Y3M | 10Y minus 3M Spread | Daily | Percent |
| T10YFF | 10Y minus Fed Funds | Daily | Percent |

**When to use:** Questions about interest rates, bond markets, yield curve inversions,
recession signals. T10Y2Y and T10Y3M inversions have historically preceded recessions.
To draw a full yield curve snapshot, pull DGS1MO through DGS30 for the most recent date.

## 6. Money Supply & Credit

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| M2SL | M2 Money Supply | Monthly | Billions $ |
| BOGMBASE | Monetary Base | Monthly | Millions $ |
| TOTRESNS | Total Reserves | Monthly | Millions $ |
| BUSLOANS | Commercial & Industrial Loans | Monthly | Billions $ |
| DRCCLACBS | Consumer Loan Delinquency Rate | Quarterly | Percent |
| DRSFRMACBS | Mortgage Delinquency Rate | Quarterly | Percent |
| TOTCI | Commercial & Industrial Loans (All Banks) | Weekly | Billions $ |

**When to use:** Questions about money supply, credit conditions, lending standards,
or financial stress. M2 growth (or contraction) is relevant to inflation debates.
Delinquency rates signal consumer financial health.

## 7. Consumer & Business Sentiment

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| UMCSENT | U of Michigan Consumer Sentiment | Monthly | Index (1966=100) |
| CSCICP03USM665S | OECD Consumer Confidence (US) | Monthly | Index |
| BSCICP03USM665S | OECD Business Confidence (US) | Monthly | Index |
| STLFSI4 | St. Louis Fed Financial Stress Index | Weekly | Index (0=normal) |
| USSLIND | Leading Economic Index (Conference Board proxy) | Monthly | Index |
| RECPROUSM156N | Smoothed Recession Probabilities | Monthly | Percent |

**When to use:** Questions about consumer confidence, recession risk, financial conditions.
STLFSI4 above zero indicates above-average financial stress. RECPROUSM156N is the
Chauvet-Piger recession probability model.

## 8. Housing

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| CSUSHPINSA | S&P/Case-Shiller Home Price Index (National) | Monthly | Index (Jan 2000=100) |
| MSPUS | Median Sales Price of Houses Sold | Quarterly | $ |
| HOUST | Housing Starts | Monthly | Thousands (annual rate) |
| PERMIT | Building Permits | Monthly | Thousands (annual rate) |
| MORTGAGE30US | 30-Year Fixed Mortgage Rate | Weekly | Percent |
| MORTGAGE15US | 15-Year Fixed Mortgage Rate | Weekly | Percent |
| MSACSR | Monthly Supply of New Houses | Monthly | Months |
| RRVRUSQ156N | Rental Vacancy Rate | Quarterly | Percent |
| EXHOSLUSM495S | Existing Home Sales | Monthly | Number (annual rate) |

**When to use:** Questions about housing markets, affordability, mortgage rates,
construction activity. Housing is a key transmission mechanism for monetary policy —
rate hikes hit housing first.

## 9. Trade & International

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| BOPGSTB | Trade Balance (Goods & Services) | Monthly | Millions $ |
| DTWEXBGS | Trade-Weighted Dollar Index (Broad) | Daily | Index (Jan 2006=100) |
| DEXUSEU | USD/EUR Exchange Rate | Daily | $ per Euro |
| IR3TIB01JPM156N | Japan 3-Month Rate | Monthly | Percent |
| IRLTLT01DEM156N | Germany Long-Term Rate | Monthly | Percent |
| BAMLH0A0HYM2 | US High Yield Spread (ICE BofA) | Daily | Percent |

**When to use:** Questions about trade policy, the dollar, international comparisons,
or global financial conditions. High yield spreads (BAMLH0A0HYM2) are a key measure
of credit market stress.

## 10. Financial Markets

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| SP500 | S&P 500 Index | Daily | Index |
| VIXCLS | CBOE Volatility Index (VIX) | Daily | Index |
| NASDAQCOM | NASDAQ Composite | Daily | Index |
| WILLRESIPR | Wilshire US Real Estate Index | Daily | Price Index |
| DCOILWTICO | WTI Crude Oil Price | Daily | $ per barrel |
| GOLDAMGBD228NLBM | Gold Price (London PM Fix) | Daily | $ per troy ounce |

**When to use:** Questions about stock markets, volatility, commodity prices. Note
that FRED's equity data may lag 1 day — for intraday data, other sources are better.

## 11. Government Finance

| Series ID | Description | Frequency | Units |
|-----------|------------|-----------|-------|
| FYFSD | Federal Surplus or Deficit | Annual | Millions $ |
| GFDEBTN | Federal Debt: Total Public Debt | Quarterly | Millions $ |
| GFDEGDQ188S | Federal Debt as % of GDP | Quarterly | Percent |
| FGEXPND | Federal Government Expenditures | Quarterly | Billions $ |
| FGRECPT | Federal Government Receipts | Quarterly | Billions $ |

**When to use:** Questions about government spending, the national debt, deficits,
or fiscal sustainability.

---

## Common Analysis Patterns

### Recession Risk Dashboard
Pull: UNRATE, T10Y2Y, T10Y3M, RECPROUSM156N, STLFSI4, ICSA, UMCSENT

### Inflation Deep Dive
Pull: CPIAUCSL, CPILFESL, PCEPILFE, MEDCPIM158SFRBCLE, T10YIE, MICH, PPIFIS

### Fed Policy Analysis
Pull: FEDFUNDS, DFF, WALCL, DGS2, DGS10, T10Y2Y, PCEPILFE

### Labor Market Health
Pull: UNRATE, U6RATE, PAYEMS, CIVPART, CES0500000003, JTSJOL, JTSQUR, LNS12300060

### Housing Market Check
Pull: CSUSHPINSA, MORTGAGE30US, HOUST, PERMIT, MSPUS, EXHOSLUSM495S

### Dollar & Trade
Pull: DTWEXBGS, BOPGSTB, DEXUSEU, BAMLH0A0HYM2
