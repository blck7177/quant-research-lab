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


def _avg_corr_63(returns: pd.DataFrame) -> pd.Series:
    vals = []
    idx = []
    for i in range(62, len(returns)):
        window = returns.iloc[i - 62 : i + 1]
        corr = window.corr().values
        tri = corr[np.triu_indices_from(corr, k=1)]
        vals.append(np.nanmean(tri))
        idx.append(returns.index[i])
    return pd.Series(vals, index=idx)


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
    avg_corr63 = _avg_corr_63(returns)

    breadth = (tr126 > 0).mean(axis=1)
    spy_trend = tr126[spy]
    spy_vol_ratio = vol63[spy] / vol252[spy]

    rebalance_dates = prices.index[long_vol_window - 1 :: rebalance_step]
    weights = pd.DataFrame(0.0, index=rebalance_dates, columns=prices.columns)

    for dt in rebalance_dates:
        if dt not in tr126.index:
            continue

        corr_state = avg_corr63.reindex([dt]).iloc[0] if dt in avg_corr63.index else np.nan
        trend_state = spy_trend.loc[dt]
        breadth_state = breadth.loc[dt]
        vol_state = spy_vol_ratio.loc[dt]

        regime_score = 0.0
        if pd.notna(trend_state):
            regime_score += 1.2 * np.tanh(trend_state * 3.0)
        if pd.notna(breadth_state):
            regime_score += 1.0 * (breadth_state - 0.5)
        if pd.notna(vol_state):
            regime_score += -0.9 * (vol_state - 1.0)
        if pd.notna(corr_state):
            regime_score += -0.5 * (corr_state - 0.3)

        blend = float(1.0 / (1.0 + np.exp(-regime_score)))

        offensive = pd.Series(0.0, index=prices.columns)
        defensive = pd.Series(0.0, index=prices.columns)

        # Offensive sleeve: strong trailing trends with supportive volatility.
        off_elig = (tr126.loc[dt] > 0) & (vol63.loc[dt] < vol252.loc[dt])
        off_elig = off_elig.fillna(False)
        if off_elig.any():
            off_rank = pd.DataFrame({"tr": tr126.loc[dt], "vol": vol63.loc[dt]}).loc[off_elig]
            off_rank = off_rank.assign(score=lambda x: 0.8 * x["tr"] - 0.2 * x["vol"])
            off_rank = off_rank.sort_values(["score", "tr"], ascending=False).head(4)
            off_scores = off_rank["score"].clip(lower=0.0)
            if off_scores.sum() > 0:
                offensive.loc[off_rank.index] = off_scores / off_scores.sum()
            else:
                offensive.loc[off_rank.index] = 1.0 / len(off_rank)

        # Defensive sleeve: positive-trend assets with lower beta to SPY.
        def_elig = (tr126.loc[dt] > 0) & np.isfinite(beta.loc[dt])
        def_elig = def_elig.fillna(False)
        if def_elig.any():
            def_rank = pd.DataFrame(
                {"tr": tr126.loc[dt], "vol": vol63.loc[dt], "beta": beta.loc[dt]}
            ).loc[def_elig]
            def_rank = def_rank.assign(score=lambda x: 0.55 * x["tr"] - 0.30 * x["beta"] - 0.15 * x["vol"])
            def_rank = def_rank.sort_values(["score", "tr"], ascending=False).head(3)
            def_scores = def_rank["score"].clip(lower=0.0)
            if def_scores.sum() > 0:
                defensive.loc[def_rank.index] = def_scores / def_scores.sum()
            else:
                defensive.loc[def_rank.index] = 1.0 / len(def_rank)

        final = blend * offensive + (1.0 - blend) * defensive
        final = final.clip(lower=0.0)
        row_sum = float(final.sum())
        if row_sum > 0:
            weights.loc[dt] = final / row_sum

    return weights
