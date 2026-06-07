from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from engine.costs import compute_turnover, apply_transaction_costs
from engine.metrics import compute_metrics


@dataclass
class BacktestContext:
    prices: pd.DataFrame
    returns: pd.DataFrame
    tickers: list[str]
    start: str
    end: str
    split: str


def validate_weights(
    weights: pd.DataFrame, returns: pd.DataFrame, max_row_sum: float = 1.0
) -> None:
    if not isinstance(weights, pd.DataFrame):
        raise TypeError("generate_weights(context) must return a pandas DataFrame.")

    if weights.empty:
        raise ValueError("Weights DataFrame is empty.")

    missing_cols = set(weights.columns) - set(returns.columns)
    if missing_cols:
        raise ValueError(
            f"Weights contain tickers not present in returns: {sorted(missing_cols)}"
        )

    if weights.isna().any().any():
        raise ValueError("Weights contain NaN values.")

    if (weights < 0).any().any():
        raise ValueError("Phase 1A requires long-only weights. Negative weights found.")

    row_sums = weights.sum(axis=1)
    if (row_sums > max_row_sum + 1e-9).any():
        raise ValueError(
            "Phase 1A requires sum(weights) <= 1.0 on every rebalance date."
        )

    if weights.index.min() < returns.index.min() or weights.index.max() > returns.index.max():
        raise ValueError(
            "Weights index must be inside the available train return dates."
        )


def run_backtest(
    context: BacktestContext,
    weights: pd.DataFrame,
    transaction_cost_bps: float,
    annualization_days: int,
    max_row_sum: float = 1.0,
) -> dict:
    returns = context.returns.copy()
    weights = weights.copy()
    weights.index = pd.to_datetime(weights.index)
    weights = weights.sort_index()

    validate_weights(weights, returns, max_row_sum=max_row_sum)

    daily_weights = weights.reindex(returns.index).ffill().fillna(0.0)

    # Shift by one day so same-day weights do not trade on same-day returns.
    effective_weights = daily_weights.shift(1).fillna(0.0)

    gross_returns = (effective_weights * returns).sum(axis=1)
    turnover = compute_turnover(daily_weights)
    net_returns = apply_transaction_costs(gross_returns, turnover, transaction_cost_bps)

    equity_curve = (1 + net_returns).cumprod()
    metrics = compute_metrics(net_returns, turnover, annualization_days=annualization_days)

    return {
        "metrics": metrics,
        "weights": daily_weights,
        "turnover": turnover,
        "portfolio_returns": net_returns,
        "equity_curve": equity_curve,
    }
