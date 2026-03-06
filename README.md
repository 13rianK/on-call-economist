# On-Call Economist

A Claude Code skill that acts as your personal PhD macroeconomist. Ask it about current economic conditions, Fed policy, inflation, labor markets, or geopolitical shocks — and it will research what leading economists are saying, pull live data from FRED, generate charts, and deliver rigorous but accessible analysis.

Built for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and [Cowork](https://claude.ai).

![Yield Curve Example](examples/yield_curve_example.png)

## What It Does

- **Conversational macro analysis** — Ask plain-language questions ("Is the economy heading for a recession?") and get data-driven answers with specific numbers, charts, and citations
- **Live FRED data** — Pulls from 50+ curated economic time series covering GDP, inflation, labor, rates, housing, trade, and financial markets
- **Chart generation** — Produces publication-quality line charts, multi-series comparisons, yield curve snapshots, and bar charts with recession shading and source attribution
- **Balanced perspective** — Always presents tradeoffs and competing views. Attributes opinions to specific economists and institutions rather than taking sides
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
git clone https://github.com/YOUR_USERNAME/on-call-economist.git
claude install-skill ./on-call-economist
```

### Manual Installation

Copy the entire `on-call-economist/` directory into your Claude Code skills folder:

```
~/.claude/skills/on-call-economist/
├── SKILL.md
├── scripts/
│   ├── fred_fetch.py
│   └── fred_chart.py
└── references/
    └── fred_series_guide.md
```

## FRED API Key Setup

The skill pulls live economic data from the Federal Reserve's FRED database. You'll need a free API key:

1. Go to [fred.stlouisfed.org/docs/api/api_key.html](https://fred.stlouisfed.org/docs/api/api_key.html)
2. Create a free account (or sign in)
3. Request an API key — approval is instant
4. Set it in your environment:

```bash
export FRED_API_KEY=your_key_here
```

Add this to your `.bashrc`, `.zshrc`, or equivalent to persist it.

> **Note:** The skill works without a FRED key — it will fall back to web search for current data — but live FRED access enables chart generation and more precise data citations.

### Dependencies

The scripts will auto-install their dependencies on first run, but you can install them manually:

```bash
pip install requests pandas matplotlib
```

## Usage Examples

Once installed, just ask economics questions in Claude Code or Cowork:

**Broad macro overview:**
> "What's the current state of the US economy? Any signs of a slowdown?"

**Fed policy debate:**
> "The Fed kept rates unchanged. What's the case for cutting vs holding?"

**Data and charts:**
> "Pull the yield curve and inflation data and tell me what they're signaling."

**Geopolitical shocks:**
> "Oil prices just spiked 20% on Middle East tensions. What does this mean for the economy?"

**Weekly briefing:**
> "Put together my weekly economic briefing for tomorrow morning — 1 page, CEO-level."

## Architecture

```
on-call-economist/
├── SKILL.md                          # Core skill prompt and workflow
├── scripts/
│   ├── fred_fetch.py                 # FRED API data fetcher (series, search, latest values)
│   └── fred_chart.py                 # Chart generator (line, multi, yield curve, bar)
├── references/
│   └── fred_series_guide.md          # 50+ curated FRED series organized by category
└── examples/
    ├── yield_curve_example.png       # Sample yield curve output
    ├── inflation_trends_example.png  # Sample inflation chart
    └── scenario_analysis_example.png # Sample scenario analysis dashboard
```

### How It Works

1. **SKILL.md** defines the economist persona, reasoning framework, and workflow (understand → research → pull data → synthesize → invite follow-up)
2. When triggered, the skill uses **web search** to find current analysis from the Fed, economists, and financial institutions
3. It uses **fred_fetch.py** to pull live data from FRED and **fred_chart.py** to generate visualizations
4. The **fred_series_guide.md** reference provides a curated catalog of series IDs organized by topic, with "common analysis patterns" for quick lookups (e.g., "Recession Risk Dashboard" = UNRATE + T10Y2Y + T10Y3M + RECPROUSM156N + STLFSI4 + ICSA + UMCSENT)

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
- International macro coverage (ECB, BOJ, PBOC data sources)
- Integration with other data APIs (BLS, BEA, Census)
=======
# on-call-economist
A Claude Code skill that acts as your personal PhD macroeconomist. Ask it about current economic conditions, Fed policy, inflation, labor markets, or geopolitical shocks — and it will research what leading economists are saying, pull live data from FRED, generate charts, and deliver rigorous but accessible analysis.
