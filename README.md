# On-Call Economist

A Claude Code skill that acts as your personal PhD macroeconomist. Ask it about current economic conditions, Fed policy, inflation, labor markets, or geopolitical shocks — and it will research what leading economists are saying, pull live data from FRED, generate charts, and deliver rigorous but accessible analysis.

Built for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and [Cowork](https://claude.ai).

![Yield Curve Example](examples/yield_curve_example.png)

## What It Does

- **Conversational macro analysis** — Ask plain-language questions ("Is the economy heading for a recession?") and get data-driven answers with specific numbers, charts, and citations
- **Live FRED data** — Pulls from 50+ curated economic time series covering GDP, inflation, labor, rates, housing, trade, and financial markets
- **Real-time market data** — Uses `market_indicators.py` (no API key required) for live equity indices, Treasury yields, VIX, credit proxies, FX, and commodities via yfinance
- **GDP nowcast tracking** — Fetches the Atlanta Fed GDPNow and NY Fed Staff Nowcast for current-quarter GDP tracking estimates before official BEA releases
- **Economic release calendar** — Dynamically generates the next 30 days of upcoming data releases (CPI, jobs, FOMC, PCE, etc.) with market impact ratings
- **Statistical analysis** — Runs HP-filter trend decomposition (structural vs. cyclical), rolling correlations, second-derivative acceleration analysis, and volatility regime classification via `ts_analysis.py`
- **Scenario alignment scoring** — Scores current data against four canonical scenarios (soft landing, recession, stagflation, inflation reacceleration) with indicator-level alignment percentages via `scenario_builder.py`
- **International macro comparison** — Compares policy rates, CPI, unemployment, and bond yields across G7 + select EM economies (10 countries) with divergence analysis and FX implications via `intl_macro.py`
- **Chart generation** — Produces publication-quality line charts, multi-series comparisons, yield curve snapshots, bar charts, correlation heatmaps, scatter plots (Phillips curve, Okun's Law), and dual-axis overlays — all with recession shading and source attribution
- **Balanced perspective** — Always presents tradeoffs and competing views. Attributes opinions to specific economists and institutions rather than taking sides
- **Quick-answer patterns** — Recognizes simple factual questions ("What's unemployment?", "Is the yield curve inverted?") and responds concisely rather than launching into full analysis
- **Weekly briefings** — Can generate concise 1-page executive briefings summarizing last week's developments, the current outlook, and the data calendar ahead
- **Geopolitical analysis** — Handles shock scenarios (oil supply disruptions, trade conflicts) with structured scenario analysis and transmission channel frameworks
- **Summary reports** — After a deep conversation, offers to compile everything into a structured report with charts and sources

## Installation

### Claude Code

```bash
claude install-skill /path/to/on-call-economist
```

Or clone this repo and point Claude Code at it:

```bash
git clone https://github.com/13rianK/on-call-economist.git
claude install-skill ./on-call-economist
```

### Manual Installation

Copy the entire `on-call-economist/` directory into your Claude Code skills folder:

```
~/.claude/skills/on-call-economist/
├── SKILL.md
├── scripts/
│   ├── fred_fetch.py          # FRED API data fetcher
│   ├── fred_chart.py          # Chart generator (7 chart types)
│   ├── market_indicators.py   # Real-time market data (yfinance, no API key needed)
│   ├── nowcast_tracker.py     # GDP nowcast + release calendar (no API key needed)
│   ├── ts_analysis.py         # Statistical analysis (HP-filter, correlation, acceleration, volatility)
│   ├── scenario_builder.py    # Scenario alignment scoring (soft landing / recession / stagflation / reaccel)
│   └── intl_macro.py          # International macro comparison (G7 + EM, 10 countries)
└── references/
    ├── fred_series_guide.md   # 50+ US series catalog + aliases + release calendar
    ├── economists_playbook.md # Analytical flows + economist profiles + tool selection guide
    └── intl_series_guide.md   # International FRED series catalog + country notes + frameworks
```

## API Keys & Dependencies

### FRED API Key (optional but recommended)

The skill uses the Federal Reserve's FRED database for historical macro series. You'll need a free API key:

1. Go to [fred.stlouisfed.org/docs/api/api_key.html](https://fred.stlouisfed.org/docs/api/api_key.html)
2. Create a free account (or sign in)
3. Request an API key — approval is instant
4. Set it in your environment:

```bash
export FRED_API_KEY=your_key_here
```

Add this to your `.bashrc`, `.zshrc`, or equivalent to persist it.

> **Note:** `market_indicators.py` and `nowcast_tracker.py` do **not** require a FRED key — they use yfinance and public web scraping. The skill can provide rich real-time analysis even without a FRED key, falling back to web search for historical series.

### Dependencies

The scripts will auto-install their dependencies on first run, but you can install them manually:

```bash
pip install requests pandas matplotlib yfinance beautifulsoup4
```

## Usage Examples

Once installed, just ask economics questions in Claude Code or Cowork:

**Quick factual lookups (no full analysis workflow):**
> "What's the current unemployment rate?"
> "Is the yield curve inverted right now?"
> "When is the next Fed meeting?"
> "What are markets doing today?"

**Current-quarter GDP tracking:**
> "What's GDP tracking at for this quarter? I want the real-time estimates."

**Broad macro overview:**
> "What's the current state of the US economy? Any signs of a slowdown?"

**Fed policy debate:**
> "The Fed kept rates unchanged. What's the case for cutting vs holding?"

**Data and charts:**
> "Pull the yield curve and inflation data and tell me what they're signaling."

**Statistical analysis:**
> "Is inflation structural or cyclical right now? Can you decompose the trend?"
> "Is the labor market cooling faster or slower than last quarter?"
> "How correlated are stocks and bonds right now vs. historically?"

**Scenario analysis:**
> "Are we heading for a recession or a soft landing? What does the data say?"
> "How likely is an inflation reacceleration from here?"
> "Score the current data against the four main macro scenarios."

**International macro:**
> "How does US inflation compare to Europe and Japan?"
> "Is the Fed more hawkish than the ECB? What does the divergence mean for the dollar?"
> "Which G7 central bank has the most room to cut rates?"

**Geopolitical shocks:**
> "Oil prices just spiked 20% on Middle East tensions. What does this mean for the economy?"

**Weekly briefing:**
> "Put together my weekly economic briefing for tomorrow morning — 1 page, CEO-level."

## Terminal Shortcuts

Add these to your `~/.zshrc` or `~/.bashrc` for quick access from anywhere in your terminal:

```bash
# One-shot query (prints answer and exits)
economist() {
  claude -p "/on-call-economist $*"
}

# Interactive session (for back-and-forth follow-ups)
economist-chat() {
  claude "/on-call-economist $*"
}
```

After saving, run `source ~/.zshrc` (or restart your terminal). Then:

```bash
economist "What's the current inflation trend?"
economist "Weekly briefing for Monday morning"
economist-chat "Walk me through what the yield curve is signaling"
```

The `economist` command runs a single query and prints the result — great for quick lookups or piping into other tools. The `economist-chat` command opens a full interactive session where you can ask follow-up questions, request charts, and eventually ask for a summary report.

## Architecture

```
on-call-economist/
├── SKILL.md                          # Core skill prompt and workflow
├── scripts/
│   ├── fred_fetch.py                 # FRED API data fetcher (series, search, latest values)
│   ├── fred_chart.py                 # Chart generator (7 types: line, multi, yield curve, bar, heatmap, scatter, dual)
│   ├── market_indicators.py          # Real-time market data (equities, yields, FX, VIX)
│   ├── nowcast_tracker.py            # GDP nowcast + economic release calendar
│   ├── ts_analysis.py               # Statistical analysis (HP-filter, correlation, acceleration, volatility)
│   ├── scenario_builder.py          # Scenario alignment scoring (4 canonical macro scenarios)
│   └── intl_macro.py                # International macro comparison (G7 + EM, 10 countries)
├── references/
│   ├── fred_series_guide.md          # 50+ US FRED series organized by category
│   ├── economists_playbook.md        # Curated analytical flows + economist profiles + tool selection guide
│   └── intl_series_guide.md          # International FRED series catalog + country notes + analytical frameworks
└── examples/
    ├── yield_curve_example.png       # Sample yield curve output
    ├── inflation_trends_example.png  # Sample inflation chart
    └── scenario_analysis_example.png # Sample scenario analysis dashboard
```

### How It Works

1. **SKILL.md** defines the economist persona, reasoning framework, and workflow (understand → research → pull data → synthesize → invite follow-up). It also contains a **quick-answer pattern table** so simple factual questions get direct answers rather than full analysis workflows, and guidance on when to offer deeper analytical work.
2. For market and financial conditions questions, the skill runs **market_indicators.py** (no API key) to get real-time equity indices, Treasury yields, VIX, credit proxies, FX, and commodities via yfinance. Output includes 1-day/1-week changes and 52-week percentile position.
3. For current-quarter GDP questions, the skill runs **nowcast_tracker.py** (no API key) to fetch the Atlanta Fed GDPNow and NY Fed Staff Nowcast estimates, plus dynamically generate an upcoming economic release calendar.
4. For historical analysis, it uses **fred_fetch.py** to pull from FRED and **fred_chart.py** to generate publication-quality visualizations. `fred_chart.py` supports 7 chart types: line, multi-series, yield curve, bar, correlation heatmap, scatter with regression, and dual-axis.
5. For statistical depth, **ts_analysis.py** runs HP-filter trend decomposition (separates structural trend from cyclical noise), rolling Pearson correlation matrices, second-derivative acceleration analysis (is a trend getting better or worse?), and volatility regime classification with historical percentile rank.
6. The **fred_series_guide.md** reference includes: 50+ series in 11 categories, a **Series Aliases** section (maps colloquial terms → FRED IDs), a **Data Release Calendar**, and **Interpretation Thresholds** (e.g., VIX < 15 = complacent, T10Y2Y < 0 = inverted).
7. The **economists_playbook.md** reference provides three curated analytical conversation flows (recession risk, inflation deep-dive, Fed policy analysis), named economist profiles with their frameworks and policy leans, a tool-selection decision guide, and key economic threshold tables.
8. For scenario analysis, **scenario_builder.py** scores current data against four canonical macro scenarios (soft landing, recession, stagflation, inflation reacceleration). Each scenario template defines expected indicator directions and level thresholds; the script computes a weighted alignment score (0–100%) per scenario and produces a dashboard chart ranking all four.
9. For international comparisons, **intl_macro.py** pulls comparable data for 10 economies (US, Euro Area, Germany, UK, Japan, Canada, Australia, China, Brazil, Mexico) across policy rates, CPI, unemployment, 10Y yields, and FX. The **intl_series_guide.md** reference documents every FRED series ID by country, notes on data quirks (JPY quoting, China data reliability, ECB rate types), and key analytical frameworks for policy divergence, inflation synchronization, and FX transmission.
10. Web search surfaces current economist commentary, Fed official statements, and recent data releases to complement the quantitative data.

### FRED Series Coverage

The skill covers 50+ series across 11 categories:

| Category | Example Series | Key Indicators |
|----------|---------------|----------------|
| Growth | GDP, GDPC1, INDPRO | Real GDP, Industrial Production |
| Inflation | CPIAUCSL, PCEPILFE, T10YIE | CPI, Core PCE (Fed's target), Breakevens |
| Labor | UNRATE, PAYEMS, JTSJOL | Unemployment, Payrolls, Job Openings |
| Rates | FEDFUNDS, DFF, WALCL | Fed Funds, Daily Rate, Balance Sheet |
| Yield Curve | DGS2, DGS10, T10Y2Y | 2Y/10Y Treasuries, Spread |
| Housing | CSUSHPINSA, MORTGAGE30US | Case-Shiller, 30Y Mortgage Rate |
| Sentiment | UMCSENT, STLFSI4 | Consumer Sentiment, Financial Stress |
| Trade | DTWEXBGS, BOPGSTB | Dollar Index, Trade Balance |
| Markets | SP500, VIXCLS, DCOILWTICO | S&P 500, VIX, Oil Price |

See [references/fred_series_guide.md](references/fred_series_guide.md) for the complete catalog.

## Design Principles

- **Tradeoffs over opinions.** The skill always presents competing views with supporting evidence. If economists disagree, it says so and explains why.
- **Data first.** Every claim is anchored to specific numbers, dates, and sources. Charts are generated whenever the data tells a story.
- **Uncertainty is honest.** Economic forecasting is hard. The skill frames predictions with appropriate humility and presents scenario ranges rather than point estimates.
- **Accessible rigor.** Leads with the headline answer, then layers in supporting data and nuance. Technical terms are explained when introduced.

## License

MIT — see [LICENSE](LICENSE).

## Contributing

Issues and PRs welcome. Some areas where contributions would be especially useful:

- Additional FRED series for specific domains (energy, agriculture, banking)
- Alternative charting styles or interactive visualizations
- Expanding international coverage (more EM countries, OECD data sources)
- Integration with other data APIs (BLS, BEA, Census)
- Scenario builder templates for custom scenarios beyond the four canonical ones
- Interactive HTML dashboard output as an alternative to static PNG charts
