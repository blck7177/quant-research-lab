from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd


def _require_bundle() -> Path:
    bundle = os.environ.get("QRLAB_DATA_BUNDLE")
    if not bundle:
        raise EnvironmentError(
            "QRLAB_DATA_BUNDLE is not set.\n"
            "Analysis scripts must be run through qrlab_run_analysis, not directly with python.\n"
            "Usage: qrlab_run_analysis --script research/analysis/<your_script>.py --split train"
        )
    p = Path(bundle)
    if not p.is_dir():
        raise FileNotFoundError(f"QRLAB_DATA_BUNDLE directory not found: {p}")
    return p


def load_prices() -> pd.DataFrame:
    """Load train-split prices from the isolated data bundle.

    Must be called from within a qrlab_run_analysis execution context.
    The returned DataFrame only contains data for the authorized split —
    direct access to data/processed or data/raw is forbidden.
    """
    bundle = _require_bundle()
    prices_path = bundle / "prices.parquet"
    if not prices_path.exists():
        raise FileNotFoundError(f"prices.parquet not found in bundle: {bundle}")
    prices = pd.read_parquet(prices_path)
    prices.index = pd.to_datetime(prices.index)
    prices = prices.sort_index().ffill()
    return prices


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Compute daily log returns from price DataFrame."""
    returns = prices.pct_change().replace([float("inf"), float("-inf")], pd.NA)
    return returns.dropna(how="all")


def get_output_dir() -> Path:
    """Return the designated output directory for this analysis run.

    Write all analysis artifacts (plots, CSVs, JSON results) here so that
    the runner can collect them into the run manifest.
    """
    out = os.environ.get("QRLAB_OUTPUT_DIR")
    if not out:
        raise EnvironmentError(
            "QRLAB_OUTPUT_DIR is not set.\n"
            "Run analysis scripts through qrlab_run_analysis."
        )
    p = Path(out)
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_bundle_manifest() -> dict:
    """Return the bundle manifest — split name, date range, tickers, row count."""
    bundle = _require_bundle()
    manifest_path = bundle / "bundle_manifest.json"
    if not manifest_path.exists():
        return {}
    return json.loads(manifest_path.read_text(encoding="utf-8"))
