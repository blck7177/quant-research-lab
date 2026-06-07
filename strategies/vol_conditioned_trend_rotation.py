import numpy as np
import pandas as pd


def generate_weights(context) -> pd.DataFrame:
    prices = context.prices.copy().sort_index()

    trend_window = 126
    vol_window = 63
    vol_baseline_window = 126
    rebalance_step = 21
    volatility_exit_threshold = 1.0

    rebal_dates = prices.index[trend_window - 1 :: rebalance_step]
    weights = pd.DataFrame(0.0, index=rebal_dates, columns=prices.columns)

    for dt in rebal_dates:
        hist = prices.loc[:dt]
        if len(hist) < trend_window:
            continue

        total_return = hist.iloc[-1] / hist.shift(trend_window).iloc[-1] - 1.0
        realized_vol = hist.pct_change().rolling(vol_window).std().iloc[-1] * np.sqrt(252)
        vol_baseline = hist.pct_change().rolling(vol_baseline_window).std().iloc[-1] * np.sqrt(252)

        trend_ok = total_return > 0
        vol_ok = realized_vol < (volatility_exit_threshold * vol_baseline)
        eligible = trend_ok & vol_ok

        if eligible.any():
            active = total_return[eligible].sort_values(ascending=False)
            alloc = pd.Series(1.0 / len(active), index=active.index)
        else:
            alloc = pd.Series(dtype=float)

        if not alloc.empty:
            weights.loc[dt, alloc.index] = alloc.values

    return weights
