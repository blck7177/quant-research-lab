import pandas as pd
import numpy as np


def generate_weights(context) -> pd.DataFrame:
    prices = context.prices.copy().sort_index()

    fast_window = 63
    slow_window = 126
    lookback_window = 63

    rebal_dates = prices.index[slow_window - 1 :: 21]
    weights = pd.DataFrame(0.0, index=rebal_dates, columns=prices.columns)

    for dt in rebal_dates:
        hist = prices.loc[:dt]
        if len(hist) < slow_window:
            continue

        fast_mom = hist.pct_change(lookback_window).iloc[-1]
        ma_ratio = hist.iloc[-1] / hist.rolling(slow_window).mean().iloc[-1] - 1.0
        vol = hist.pct_change().rolling(fast_window).std().iloc[-1] * np.sqrt(252)

        score = 0.7 * fast_mom + 0.3 * ma_ratio - 0.1 * vol
        score = score.replace([np.inf, -np.inf], np.nan).fillna(-1e9)

        positive = score[score > 0.01].sort_values(ascending=False)
        if positive.empty:
            top = score.sort_values(ascending=False).head(1)
            alloc = pd.Series(1.0, index=top.index)
        else:
            alloc = positive.clip(lower=0)

        alloc = alloc / alloc.sum()
        weights.loc[dt, alloc.index] = alloc.values

    return weights
