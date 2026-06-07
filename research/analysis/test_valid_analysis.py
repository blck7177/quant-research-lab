"""Test script: valid analysis using authorized qrlab_data API.

This script should run successfully and only see train-split data.
"""
from __future__ import annotations

import json

import pandas as pd

from qrlab_data import load_prices, compute_returns, get_output_dir, get_bundle_manifest

prices = load_prices()
returns = compute_returns(prices)
out = get_output_dir()
manifest = get_bundle_manifest()

# Verify data boundary
date_min = prices.index.min()
date_max = prices.index.max()

print(f"Split: {manifest.get('split')}")
print(f"Data range: {date_min.date()} to {date_max.date()}")
print(f"Rows: {len(prices)}, Tickers: {list(prices.columns)}")

# Confirm no post-2015 data leaked in
assert str(date_max.year) <= "2015", (
    f"DATA LEAKAGE DETECTED: max date {date_max.date()} is outside train split!"
)

# Write output
result = {
    "split": manifest.get("split"),
    "date_min": str(date_min.date()),
    "date_max": str(date_max.date()),
    "rows": len(prices),
    "tickers": list(prices.columns),
    "leakage_check": "passed",
}
(out / "validation_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

print("\nData boundary check: PASSED")
print(f"Output written to: {out}")
