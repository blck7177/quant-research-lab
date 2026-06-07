from __future__ import annotations

import pandas as pd


def compute_turnover(weights: pd.DataFrame) -> pd.Series:
    weights = weights.fillna(0.0)
    return weights.diff().abs().sum(axis=1).fillna(weights.abs().sum(axis=1))


def apply_transaction_costs(
    gross_returns: pd.Series,
    turnover: pd.Series,
    transaction_cost_bps: float,
) -> pd.Series:
    cost = turnover.reindex(gross_returns.index).fillna(0.0) * (transaction_cost_bps / 10000.0)
    return gross_returns - cost
