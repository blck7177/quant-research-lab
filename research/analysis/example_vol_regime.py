"""Example analysis: volatility regime detection on train split.

This script demonstrates proper usage of the qrlab_data API.
Run via: qrlab_run_analysis --script research/analysis/example_vol_regime.py --split train
"""
from __future__ import annotations

import json

import pandas as pd

from qrlab_data import load_prices, compute_returns, get_output_dir, get_bundle_manifest

# Load data via the authorized API — do NOT use pd.read_parquet directly
prices = load_prices()
returns = compute_returns(prices)
out = get_output_dir()

manifest = get_bundle_manifest()
print(f"Bundle: split={manifest.get('split')}, rows={manifest.get('rows')}, "
      f"start={manifest.get('start')}, end={manifest.get('end')}")
print(f"Tickers: {prices.columns.tolist()}")

# Compute 21-day rolling volatility for SPY
spy_ret = returns["SPY"].dropna()
rolling_vol = spy_ret.rolling(21).std() * (252 ** 0.5)

# Classify into Low / Mid / High vol regimes
vol_33 = rolling_vol.quantile(0.33)
vol_66 = rolling_vol.quantile(0.66)
regime = rolling_vol.apply(
    lambda v: "low" if v <= vol_33 else ("high" if v >= vol_66 else "mid")
)

# Regime return statistics
regime_stats = (
    pd.DataFrame({"return": spy_ret, "regime": regime})
    .dropna()
    .groupby("regime")["return"]
    .agg(["mean", "std", "count"])
    .rename(columns={"mean": "mean_daily_return", "std": "daily_std", "count": "n_days"})
)
regime_stats["annualized_sharpe"] = (
    regime_stats["mean_daily_return"] / regime_stats["daily_std"] * (252 ** 0.5)
)

print("\nVol regime return statistics (SPY, train split):")
print(regime_stats.round(4))

# Write outputs to designated output directory
regime_stats.to_csv(out / "spy_vol_regime_stats.csv")

summary = {
    "split": manifest.get("split"),
    "date_range": {"start": str(prices.index.min().date()), "end": str(prices.index.max().date())},
    "vol_thresholds": {"33pct": round(float(vol_33), 4), "66pct": round(float(vol_66), 4)},
    "regime_counts": regime.value_counts().to_dict(),
}
(out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

print(f"\nOutputs written to: {out}")
