from __future__ import annotations

import numpy as np
import pandas as pd


def _realized_vol(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    return prices.pct_change().rolling(window).std(ddof=0) * np.sqrt(252.0)


def _total_return(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    return prices / prices.shift(window) - 1.0


def _avg_corr(returns: pd.DataFrame, window: int = 63) -> pd.Series:
    vals, idx = [], []
    for i in range(window - 1, len(returns)):
        w = returns.iloc[i - window + 1 : i + 1]
        c = w.corr().values
        tri = c[np.triu_indices_from(c, k=1)]
        vals.append(np.nanmean(tri))
        idx.append(returns.index[i])
    return pd.Series(vals, index=idx)


def _features(prices: pd.DataFrame) -> pd.DataFrame:
    rets = prices.pct_change()
    tr126 = _total_return(prices, 126)
    vol63 = _realized_vol(prices, 63)
    vol252 = _realized_vol(prices, 252)
    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    breadth = (tr126 > 0).mean(axis=1)
    corr63 = _avg_corr(rets, 63)
    disp126 = tr126.std(axis=1)
    out = pd.DataFrame(index=prices.index)
    out["spy_trend"] = tr126[spy]
    out["breadth"] = breadth
    out["spy_vol_ratio"] = vol63[spy] / vol252[spy]
    out["avg_corr63"] = corr63.reindex(prices.index)
    out["dispersion126"] = disp126
    return out


def _standardize_window(x: pd.DataFrame) -> tuple[np.ndarray, pd.Series, pd.Series]:
    clean = x.ffill().bfill()
    mu = clean.mean(axis=0)
    sd = clean.std(axis=0, ddof=0).replace(0.0, 1.0)
    z = ((clean - mu) / sd).to_numpy()
    return z, mu, sd


def _kmeans_fit(x: np.ndarray, n_clusters: int, n_iter: int = 30, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if len(x) < n_clusters:
        raise ValueError("not enough rows for kmeans")
    idx = rng.choice(len(x), size=n_clusters, replace=False)
    centers = x[idx].copy()
    for _ in range(n_iter):
        d2 = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        labels = d2.argmin(axis=1)
        new_centers = centers.copy()
        for k in range(n_clusters):
            mask = labels == k
            if mask.any():
                new_centers[k] = x[mask].mean(axis=0)
            else:
                new_centers[k] = x[d2.min(axis=1).argmax()]
        if np.allclose(new_centers, centers):
            break
        centers = new_centers
    return centers


def _kmeans_predict(x: np.ndarray, centers: np.ndarray) -> np.ndarray:
    d2 = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    return d2.argmin(axis=1), d2


def _score_center(center: np.ndarray) -> float:
    return float(1.35 * center[0] + 1.00 * center[1] - 1.15 * center[2] - 0.60 * center[3] - 0.30 * center[4])


def _offensive_weights(prices: pd.DataFrame, dt: pd.Timestamp) -> pd.Series:
    returns = prices.pct_change()
    tr126 = _total_return(prices, 126)
    vol63 = _realized_vol(prices, 63)
    vol252 = _realized_vol(prices, 252)
    elig = (tr126.loc[dt] > 0) & (vol63.loc[dt] < vol252.loc[dt])
    elig = elig.fillna(False)
    w = pd.Series(0.0, index=prices.columns)
    if elig.any():
        rank = pd.DataFrame({"tr": tr126.loc[dt], "vol": vol63.loc[dt]}).loc[elig]
        rank = rank.assign(score=lambda x: (0.8 * x["tr"] - 0.2 * x["vol"]).clip(lower=0.0))
        rank = rank.sort_values(["score", "tr"], ascending=False).head(5)
        s = rank["score"].clip(lower=0.0)
        if s.sum() > 0:
            w.loc[rank.index] = s / s.sum()
        else:
            w.loc[rank.index] = 1.0 / len(rank)
    return w


def _defensive_weights(prices: pd.DataFrame, dt: pd.Timestamp) -> pd.Series:
    returns = prices.pct_change()
    tr126 = _total_return(prices, 126)
    vol63 = _realized_vol(prices, 63)
    vol252 = _realized_vol(prices, 252)
    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    beta = pd.DataFrame(index=returns.index, columns=returns.columns, dtype=float)
    spy_ret = returns[spy]
    var = spy_ret.rolling(126).var(ddof=0)
    for col in returns.columns:
        beta[col] = returns[col].rolling(126).cov(spy_ret) / var

    elig = (tr126.loc[dt] > 0) & np.isfinite(beta.loc[dt])
    elig = elig.fillna(False)
    w = pd.Series(0.0, index=prices.columns)
    if elig.any():
        rank = pd.DataFrame({"tr": tr126.loc[dt], "vol": vol63.loc[dt], "beta": beta.loc[dt]}).loc[elig]
        rank = rank.assign(score=lambda x: (0.55 * x["tr"] - 0.30 * x["beta"] - 0.15 * x["vol"]).clip(lower=0.0))
        rank = rank.sort_values(["score", "tr"], ascending=False).head(3)
        s = rank["score"].clip(lower=0.0)
        if s.sum() > 0:
            w.loc[rank.index] = s / s.sum()
        else:
            w.loc[rank.index] = 1.0 / len(rank)
    return w


def generate_weights(context) -> pd.DataFrame:
    prices = context.prices.copy().sort_index().ffill().dropna()
    feat = _features(prices)

    lookback = 504
    n_clusters = 5
    rebalance_step = 21

    rebals = prices.index[max(lookback, 252) - 1 :: rebalance_step]
    weights = pd.DataFrame(0.0, index=rebals, columns=prices.columns)

    for dt in rebals:
        hist = feat.loc[:dt].tail(lookback).dropna()
        if len(hist) < max(126, lookback // 2):
            continue

        z, mu, sd = _standardize_window(hist)
        current = ((hist.iloc[[-1]].ffill().bfill() - mu) / sd).to_numpy()[0]

        if len(z) > n_clusters:
            centers = _kmeans_fit(z[:-1], n_clusters=n_clusters)
            label, d2 = _kmeans_predict(current.reshape(1, -1), centers)
            label = int(label[0])
            d2 = d2[0]
            scores = np.array([_score_center(c) for c in centers])
            label_score = scores[label]
            scaled = (label_score - scores.min()) / (scores.max() - scores.min() + 1e-9)
            # Cluster confidence: larger gap between nearest and second-nearest clusters -> slightly more aggressive.
            order = np.sort(d2)
            confidence = float(np.clip(1.0 - (order[0] / (order[1] + 1e-9)) if len(order) > 1 else 0.5, 0.0, 1.0))
            regime_weight = 0.10 + 0.80 * scaled + 0.10 * confidence
        else:
            regime_weight = 0.5

        off = _offensive_weights(prices.loc[:dt], dt)
        deff = _defensive_weights(prices.loc[:dt], dt)
        w = regime_weight * off + (1.0 - regime_weight) * deff
        if w.sum() > 0:
            w = w / w.sum()

        weights.loc[dt] = w.reindex(weights.columns).fillna(0.0)

    return weights
