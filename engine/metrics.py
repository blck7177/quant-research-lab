from __future__ import annotations

import math
import pandas as pd


def compute_metrics(
    portfolio_returns: pd.Series,
    turnover: pd.Series | None = None,
    annualization_days: int = 252,
) -> dict:
    r = portfolio_returns.dropna()

    if r.empty:
        return {
            "cagr": None,
            "volatility": None,
            "sharpe": None,
            "max_drawdown": None,
            "turnover": None,
            "hit_rate": None,
        }

    equity = (1 + r).cumprod()
    years = len(r) / annualization_days

    cagr = float(equity.iloc[-1] ** (1 / years) - 1) if years > 0 else None
    vol = float(r.std() * math.sqrt(annualization_days)) if len(r) > 1 else None
    sharpe = float((r.mean() / r.std()) * math.sqrt(annualization_days)) if r.std() != 0 else None

    drawdown = equity / equity.cummax() - 1
    max_drawdown = float(drawdown.min())

    avg_turnover = (
        float(turnover.dropna().mean())
        if turnover is not None and not turnover.dropna().empty
        else None
    )
    hit_rate = float((r > 0).mean())

    return {
        "cagr": cagr,
        "volatility": vol,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown,
        "turnover": avg_turnover,
        "hit_rate": hit_rate,
    }
