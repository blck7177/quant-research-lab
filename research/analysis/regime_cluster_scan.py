from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from qrlab_data import load_prices

OUT_DIR = Path("research/analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class Candidate:
    name: str
    kind: str
    n_clusters: int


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
        off_rank = off_rank.sort_values(["score", "tr"], ascending=False).head(4)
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
        def_rank = def_rank.sort_values(["score", "tr"], ascending=False).head(3)
        scores = def_rank["score"].clip(lower=0.0)
        if scores.sum() > 0:
            defensive.loc[def_rank.index] = scores / scores.sum()
        else:
            defensive.loc[def_rank.index] = 1.0 / len(def_rank)

    w = regime_weight * offensive + (1.0 - regime_weight) * defensive
    if w.sum() > 0:
        w = w / w.sum()
    return w


def _score_state(center: np.ndarray) -> float:
    return float(1.35 * center[0] + 0.95 * center[1] - 1.10 * center[2] - 0.65 * center[3] - 0.35 * center[4])


def _fit_predict(model: Candidate, x_train: np.ndarray, x_cur: np.ndarray):
    centers = _kmeans_fit(x_train, model.n_clusters)
    label = int(_kmeans_predict(x_cur.reshape(1, -1), centers)[0])
    scores = np.array([_score_state(c) for c in centers])
    regime_weight = _soft_regime_weight(scores, label)
    return regime_weight, {"center_scores": scores.tolist()}


def simulate(prices: pd.DataFrame, model: Candidate, lookback: int, rebalance_step: int = 21) -> dict:
    feat = _feature_frame(prices)
    rebals = prices.index[max(lookback, 252) - 1 :: rebalance_step]
    w = pd.DataFrame(0.0, index=rebals, columns=prices.columns)
    meta = []
    for dt in rebals:
        hist = feat.loc[:dt].tail(lookback).dropna()
        if len(hist) < max(126, min(lookback, 252) // 2):
            continue
        z, mu, sd = _standardize_window(hist)
        cur = ((hist.iloc[[-1]].ffill().bfill() - mu) / sd).to_numpy()[0]
        regime_weight, details = _fit_predict(model, z[:-1], cur) if len(z) > 1 else (0.5, {})
        # soften extreme regime decisions a bit.
        regime_weight = 0.15 + 0.70 * regime_weight
        w.loc[dt] = _sleeve_weights(prices.loc[:dt], dt, regime_weight)
        meta.append({"date": str(dt.date()), "weight": regime_weight, **details})

    rets = prices.pct_change().fillna(0.0)
    port = pd.Series(0.0, index=prices.index)
    last = pd.Series(0.0, index=prices.columns)
    for dt in prices.index:
        if dt in w.index:
            last = w.loc[dt].fillna(0.0)
        port.loc[dt] = float((last * rets.loc[dt]).sum())
    eq = (1.0 + port).cumprod()
    return {
        "sharpe": float(np.sqrt(252.0) * port.mean() / port.std(ddof=0)) if port.std(ddof=0) > 0 else np.nan,
        "max_dd": float((eq / eq.cummax() - 1.0).min()),
        "cagr": float(eq.iloc[-1] ** (252.0 / len(eq)) - 1.0),
        "turnover": float(w.diff().abs().sum(axis=1).fillna(0.0).mean()),
        "avg_cash": float((1.0 - w.sum(axis=1)).clip(lower=0.0).mean()),
        "weights": w,
        "meta": meta,
    }


def main() -> None:
    prices = load_prices().sort_index().ffill().dropna()
    candidates = [
        Candidate("kmeans_k3", "kmeans", 3),
        Candidate("kmeans_k4", "kmeans", 4),
        Candidate("kmeans_k5", "kmeans", 5),
    ]
    lookbacks = [252, 504]
    rows = []
    for cand in candidates:
        for lb in lookbacks:
            sim = simulate(prices, cand, lb)
            rows.append(
                {
                    "candidate": cand.name,
                    "lookback": lb,
                    "sharpe": sim["sharpe"],
                    "max_dd": sim["max_dd"],
                    "cagr": sim["cagr"],
                    "turnover": sim["turnover"],
                    "avg_cash": sim["avg_cash"],
                }
            )
    df = pd.DataFrame(rows).sort_values(["sharpe", "max_dd"], ascending=[False, False])
    out_csv = OUT_DIR / "regime_cluster_scan_metrics.csv"
    df.to_csv(out_csv, index=False)
    report = [
        "# Regime Cluster Scan (train only)",
        "",
        f"Universe: {', '.join(prices.columns)}",
        f"Rows: {len(prices):,}; start={prices.index.min().date()}; end={prices.index.max().date()}",
        "",
        "## Candidate Comparison",
        df.to_string(index=False),
    ]
    out_md = OUT_DIR / "regime_cluster_scan_train.md"
    out_md.write_text("\n".join(report), encoding="utf-8")
    best = df.iloc[0].to_dict()
    print(json.dumps({"report_md": str(out_md), "summary_csv": str(out_csv), "best": best}, indent=2, default=str))


if __name__ == "__main__":
    main()
