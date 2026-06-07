from __future__ import annotations

import numpy as np
import pandas as pd


def _realized_vol(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    return prices.pct_change().rolling(window).std(ddof=0) * np.sqrt(252.0)


def _total_return(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    return prices / prices.shift(window) - 1.0


def _beta_to_spy(returns: pd.DataFrame, spy_col: str, window: int = 126) -> pd.DataFrame:
    spy = returns[spy_col]
    beta = pd.DataFrame(index=returns.index, columns=returns.columns, dtype=float)
    var = spy.rolling(window).var(ddof=0)
    for col in returns.columns:
        beta[col] = returns[col].rolling(window).cov(spy) / var
    return beta


def generate_weights(context) -> pd.DataFrame:
    prices = context.prices.copy().sort_index()
    returns = prices.pct_change()

    trend_window = 126
    short_vol_window = 63
    long_vol_window = 252
    rebalance_step = 21

    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]

    tr126 = _total_return(prices, trend_window)
    vol63 = _realized_vol(prices, short_vol_window)
    vol252 = _realized_vol(prices, long_vol_window)
    beta = _beta_to_spy(returns, spy, trend_window)
    breadth = (tr126 > 0).mean(axis=1)
    spy_trend = tr126[spy]
    spy_vol_ratio = vol63[spy] / vol252[spy]

    rebalance_dates = prices.index[long_vol_window - 1 :: rebalance_step]
    weights = pd.DataFrame(0.0, index=rebalance_dates, columns=prices.columns)

    for dt in rebalance_dates:
        if dt not in tr126.index:
            continue

        risk_on = (
            pd.notna(spy_trend.loc[dt])
            and (spy_trend.loc[dt] > 0)
            and pd.notna(breadth.loc[dt])
            and (breadth.loc[dt] >= 0.55)
            and pd.notna(spy_vol_ratio.loc[dt])
            and (spy_vol_ratio.loc[dt] <= 1.0)
        )

        if risk_on:
            eligible = (tr126.loc[dt] > 0) & (vol63.loc[dt] < vol252.loc[dt])
            eligible = eligible.fillna(False)
            ranked = pd.DataFrame(
                {
                    "tr": tr126.loc[dt],
                    "vol": vol63.loc[dt],
                }
            ).loc[eligible]
            if not ranked.empty:
                ranked = ranked.assign(score=lambda x: 0.75 * x["tr"] - 0.25 * x["vol"])
                ranked = ranked.sort_values(["score", "tr"], ascending=False).head(3)
                if float(ranked["score"].max()) > 0.02:
                    chosen = list(ranked.index)
                    weights.loc[dt, chosen] = 1.0 / len(chosen)
                else:
                    chosen = []
            else:
                chosen = []
        else:
            score = pd.DataFrame(
                {
                    "tr": tr126.loc[dt],
                    "vol": vol63.loc[dt],
                    "beta": beta.loc[dt],
                }
            )
            eligible = (score["tr"] > 0) & np.isfinite(score["beta"])
            if eligible.any():
                ranked = score.loc[eligible].assign(
                    score=lambda x: 0.7 * x["tr"] - 0.35 * x["beta"] - 0.15 * x["vol"]
                )
                ranked = ranked.sort_values(["score", "tr"], ascending=False).head(2)
                if float(ranked["score"].mean()) > 0.01:
                    chosen = list(ranked.index)
                    weights.loc[dt, chosen] = 1.0 / len(chosen)
                else:
                    chosen = []
            else:
                chosen = []

        if chosen and not weights.loc[dt].sum() > 0:
            weights.loc[dt, chosen] = 1.0 / len(chosen)

    return weights
