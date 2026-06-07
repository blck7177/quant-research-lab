from __future__ import annotations

from pathlib import Path
import pandas as pd


def load_prices(path: str | Path, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    if path.suffix == ".parquet":
        prices = pd.read_parquet(path)
    elif path.suffix == ".csv":
        prices = pd.read_csv(path, index_col=0, parse_dates=True)
    else:
        raise ValueError(f"Unsupported dataset format: {path.suffix}")

    prices.index = pd.to_datetime(prices.index)
    prices = prices.sort_index()

    if start:
        prices = prices.loc[prices.index >= pd.Timestamp(start)]
    if end:
        prices = prices.loc[prices.index <= pd.Timestamp(end)]

    prices = prices.dropna(axis=1, how="all")
    prices = prices.ffill()

    if prices.empty:
        raise ValueError("Loaded prices are empty after date filtering.")

    return prices


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    returns = prices.pct_change().replace([float("inf"), float("-inf")], pd.NA)
    return returns.dropna(how="all")
