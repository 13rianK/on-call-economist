"""Run with: python -m unittest discover tests"""
import json, os, sys, tempfile, unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import scenario_builder as sb


def fetched(units="lin", **series):
    """Write series to a file in the shape fred_fetch.py produces, then load it."""
    body = {sid: {"series_id": sid, "requested_units": units,
                  "observations": [{"date": str(d.date()), "value": None if pd.isna(v) else float(v)}
                                   for d, v in s.items()]}
            for sid, s in series.items()}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"fetched_at": "", "series": body}, f)
    try:
        return sb.load_fred_data(f.name)
    finally:
        os.unlink(f.name)


def monthly(values):
    return pd.Series(values, index=pd.date_range("2022-01-01", periods=len(values), freq="MS"))


class ScenarioData(unittest.TestCase):
    def test_price_index_becomes_yearly_inflation(self):
        got = fetched(CPILFESL=monthly(300 * 1.03 ** (np.arange(36) / 12)))["CPILFESL"]
        self.assertAlmostEqual(got.iloc[-1], 3.0, places=6)

    def test_missing_month_does_not_shift_the_base(self):
        cpi = monthly(300 * 1.03 ** (np.arange(36) / 12))
        cpi.iloc[30] = np.nan
        self.assertAlmostEqual(fetched(CPILFESL=cpi)["CPILFESL"].iloc[-1], 3.0, places=6)

    def test_gdp_becomes_annualized_quarterly_growth(self):
        gdp = pd.Series(22000 * 1.02 ** (np.arange(8) / 4),
                        index=pd.date_range("2022-01-01", periods=8, freq="QS"))
        self.assertAlmostEqual(fetched(GDPC1=gdp)["GDPC1"].iloc[-1], 2.0, places=6)

    def test_yield_spread_is_in_basis_points(self):
        self.assertAlmostEqual(fetched(T10Y2Y=monthly([0.19, 0.19]))["T10Y2Y"].iloc[-1], 19.0)

    def test_rates_fetched_as_rates_are_kept(self):
        self.assertEqual(fetched("pc1", CPILFESL=monthly([2.5, 2.6]))["CPILFESL"].iloc[-1], 2.6)

    def test_unusable_units_are_skipped(self):
        self.assertNotIn("UNRATE", fetched("pc1", UNRATE=monthly([1.0, 2.0])))

    def test_daily_series_can_show_a_direction(self):
        days = pd.date_range("2026-01-01", "2026-06-30")
        self.assertEqual(sb.get_recent_direction(pd.Series(np.linspace(60, 90, len(days)), days))[0], "up")


if __name__ == "__main__":
    unittest.main()
