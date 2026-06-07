from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qrlab_data import load_prices

OUT_DIR = Path("research/analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)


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


def _kmeans_predict(x: np.ndarray, centers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    d2 = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    return d2.argmin(axis=1), d2


def _score_center(center: np.ndarray) -> float:
    return float(1.35 * center[0] + 1.00 * center[1] - 1.15 * center[2] - 0.60 * center[3] - 0.30 * center[4])


def _offensive_weights(prices: pd.DataFrame, dt: pd.Timestamp) -> pd.Series:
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
    rets = prices.pct_change()
    tr126 = _total_return(prices, 126)
    vol63 = _realized_vol(prices, 63)
    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    beta = pd.DataFrame(index=rets.index, columns=rets.columns, dtype=float)
    spy_ret = rets[spy]
    var = spy_ret.rolling(126).var(ddof=0)
    for col in rets.columns:
        beta[col] = rets[col].rolling(126).cov(spy_ret) / var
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


def backtest(prices: pd.DataFrame, lookback: int, n_clusters: int) -> dict:
    feat = _feature_frame(prices)
    rebals = prices.index[max(lookback, 252) - 1 :: 21]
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
            scaled = (scores[label] - scores.min()) / (scores.max() - scores.min() + 1e-9)
            order = np.sort(d2)
            confidence = float(np.clip(1.0 - (order[0] / (order[1] + 1e-9)) if len(order) > 1 else 0.5, 0.0, 1.0))
            regime_weight = 0.10 + 0.80 * scaled + 0.10 * confidence
        else:
            regime_weight = 0.5
        w = regime_weight * _offensive_weights(prices.loc[:dt], dt) + (1.0 - regime_weight) * _defensive_weights(prices.loc[:dt], dt)
        if w.sum() > 0:
            w = w / w.sum()
        weights.loc[dt] = w

    rets = prices.pct_change().fillna(0.0)
    port = pd.Series(0.0, index=prices.index)
    last = pd.Series(0.0, index=prices.columns)
    for dt in prices.index:
        if dt in weights.index:
            last = weights.loc[dt].fillna(0.0)
        port.loc[dt] = float((last * rets.loc[dt]).sum())
    eq = (1.0 + port).cumprod()
    return {
        "sharpe": float(np.sqrt(252.0) * port.mean() / port.std(ddof=0)) if port.std(ddof=0) > 0 else np.nan,
        "max_dd": float((eq / eq.cummax() - 1.0).min()),
        "cagr": float(eq.iloc[-1] ** (252.0 / len(eq)) - 1.0),
        "turnover": float(weights.diff().abs().sum(axis=1).fillna(0.0).mean()),
        "avg_cash": float((1.0 - weights.sum(axis=1)).clip(lower=0.0).mean()),
    }


def main() -> None:
    prices = load_prices().sort_index().ffill().dropna()
    rows = []
    for k in [3, 4, 5]:
        m = backtest(prices, lookback=252, n_clusters=k)
        m.update({"n_clusters": k, "lookback": 252})
        rows.append(m)
    df = pd.DataFrame(rows).sort_values(["sharpe", "max_dd"], ascending=[False, False])
    out_csv = OUT_DIR / "regime_cluster_252_scan_metrics.csv"
    df.to_csv(out_csv, index=False)
    report = [
        "# Rolling Cluster 252 Scan (train only)",
        "",
        f"Universe: {', '.join(prices.columns)}",
        f"Rows: {len(prices):,}; start={prices.index.min().date()}; end={prices.index.max().date()}",
        "",
        "## Candidate Comparison",
        df.to_string(index=False),
    ]
    out_md = OUT_DIR / "regime_cluster_252_scan_train.md"
    out_md.write_text("\n".join(report), encoding="utf-8")
    print(json.dumps({"report_md": str(out_md), "summary_csv": str(out_csv), "best": df.iloc[0].to_dict()}, indent=2))


if __name__ == "__main__":
    main()
