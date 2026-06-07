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


def _feature_frame(prices: pd.DataFrame) -> pd.DataFrame:
    rets = prices.pct_change()
    tr126 = _total_return(prices, 126)
    vol63 = _realized_vol(prices, 63)
    vol252 = _realized_vol(prices, 252)
    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    breadth = (tr126 > 0).mean(axis=1)
    corr63 = _avg_corr(rets, 63)
    disp126 = tr126.std(axis=1)
    df = pd.DataFrame(index=prices.index)
    df["spy_trend"] = tr126[spy]
    df["breadth"] = breadth
    df["spy_vol_ratio"] = vol63[spy] / vol252[spy]
    df["avg_corr63"] = corr63.reindex(prices.index)
    df["dispersion126"] = disp126
    return df


def _standardize_window(x: pd.DataFrame) -> tuple[np.ndarray, pd.Series, pd.Series]:
    clean = x.ffill().bfill()
    mu = clean.mean(axis=0)
    sd = clean.std(axis=0, ddof=0).replace(0.0, 1.0)
    z = ((clean - mu) / sd).to_numpy()
    return z, mu, sd


def _kmeans_fit(x: np.ndarray, n_clusters: int, n_iter: int = 25, seed: int = 7) -> np.ndarray:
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
                farthest = d2.min(axis=1).argmax()
                new_centers[k] = x[farthest]
        if np.allclose(new_centers, centers):
            break
        centers = new_centers
    return centers


def _kmeans_predict(x: np.ndarray, centers: np.ndarray) -> np.ndarray:
    d2 = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    return d2.argmin(axis=1)


def _score_state(center: np.ndarray) -> float:
    return float(1.35 * center[0] + 0.95 * center[1] - 1.10 * center[2] - 0.65 * center[3] - 0.35 * center[4])


def _soft_regime_weight(center_scores: np.ndarray, label: int) -> float:
    z = (center_scores - center_scores.min()) / (center_scores.max() - center_scores.min() + 1e-9)
    return float(z[label])


def _sleeve_weights(prices: pd.DataFrame, dt: pd.Timestamp, regime_weight: float) -> pd.Series:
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

    offensive = pd.Series(0.0, index=prices.columns)
    defensive = pd.Series(0.0, index=prices.columns)

    off_elig = (tr126.loc[dt] > 0) & (vol63.loc[dt] < vol252.loc[dt])
    off_elig = off_elig.fillna(False)
    if off_elig.any():
        off_rank = pd.DataFrame({"tr": tr126.loc[dt], "vol": vol63.loc[dt]}).loc[off_elig]
        off_rank = off_rank.assign(score=lambda x: 0.8 * x["tr"] - 0.2 * x["vol"])
        off_rank = off_rank.sort_values(["score", "tr"], ascending=False).head(5)
        scores = off_rank["score"].clip(lower=0.0)
        if scores.sum() > 0:
            offensive.loc[off_rank.index] = scores / scores.sum()
        else:
            offensive.loc[off_rank.index] = 1.0 / len(off_rank)

    def_elig = (tr126.loc[dt] > 0) & np.isfinite(beta.loc[dt])
    def_elig = def_elig.fillna(False)
    if def_elig.any():
        def_rank = pd.DataFrame({"tr": tr126.loc[dt], "vol": vol63.loc[dt], "beta": beta.loc[dt]}).loc[def_elig]
        def_rank = def_rank.assign(score=lambda x: 0.55 * x["tr"] - 0.30 * x["beta"] - 0.15 * x["vol"])
        def_rank = def_rank.sort_values(["score", "tr"], ascending=False).head(2)
        scores = def_rank["score"].clip(lower=0.0)
        if scores.sum() > 0:
            defensive.loc[def_rank.index] = scores / scores.sum()
        else:
            defensive.loc[def_rank.index] = 1.0 / len(def_rank)

    w = regime_weight * offensive + (1.0 - regime_weight) * defensive
    if w.sum() > 0:
        w = w / w.sum()
    return w


def generate_weights(context) -> pd.DataFrame:
    prices = context.prices.copy().sort_index().ffill().dropna()
    feat = _feature_frame(prices)

    n_clusters = 5
    lookback = 504
    rebalance_step = 21

    rebals = prices.index[max(lookback, 252) - 1 :: rebalance_step]
    weights = pd.DataFrame(0.0, index=rebals, columns=prices.columns)

    for dt in rebals:
        hist = feat.loc[:dt].tail(lookback).dropna()
        if len(hist) < max(126, min(lookback, 252) // 2):
            continue
        z, mu, sd = _standardize_window(hist)
        current = ((hist.iloc[[-1]].ffill().bfill() - mu) / sd).to_numpy()[0]
        if len(z) > 1:
            centers = _kmeans_fit(z[:-1], n_clusters)
            label = int(_kmeans_predict(current.reshape(1, -1), centers)[0])
            scores = np.array([_score_state(c) for c in centers])
            regime_weight = _soft_regime_weight(scores, label)
        else:
            regime_weight = 0.5
        regime_weight = 0.30 + 0.65 * regime_weight
        weights.loc[dt] = _sleeve_weights(prices.loc[:dt], dt, regime_weight)

    return weights
