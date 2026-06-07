from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qrlab_data import load_prices

OUT_DIR = Path("research/analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def sharpe(x: pd.Series) -> float:
    x = x.dropna()
    if x.std(ddof=0) == 0 or len(x) < 2:
        return float("nan")
    return np.sqrt(252.0) * x.mean() / x.std(ddof=0)


def max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    dd = equity / peak - 1.0
    return float(dd.min())


def corr_63(r: pd.DataFrame) -> pd.Series:
    vals = []
    idx = []
    for i in range(62, len(r)):
        window = r.iloc[i - 62 : i + 1]
        c = window.corr().values
        tri = c[np.triu_indices_from(c, k=1)]
        vals.append(np.nanmean(tri))
        idx.append(r.index[i])
    return pd.Series(vals, index=idx)


def realized_vol(r: pd.DataFrame, window: int) -> pd.DataFrame:
    return r.rolling(window).std(ddof=0) * np.sqrt(252.0)


def total_return(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    return prices / prices.shift(window) - 1.0


def beta_to_spy(r: pd.DataFrame, spy_col: str, window: int = 126) -> pd.DataFrame:
    spy = r[spy_col]
    out = pd.DataFrame(index=r.index, columns=r.columns, dtype=float)
    for col in r.columns:
        cov = r[col].rolling(window).cov(spy)
        var = spy.rolling(window).var(ddof=0)
        out[col] = cov / var
    return out


def build_baseline(prices: pd.DataFrame) -> pd.DataFrame:
    tr = total_return(prices, 126)
    vol = realized_vol(prices.pct_change(), 63)
    base = realized_vol(prices.pct_change(), 126)
    rebals = prices.index[125::21]
    w = pd.DataFrame(0.0, index=rebals, columns=prices.columns)
    for dt in rebals:
        if dt not in tr.index:
            continue
        elig = (tr.loc[dt] > 0) & (vol.loc[dt] < base.loc[dt])
        elig = elig.fillna(False)
        if elig.any():
            chosen = tr.loc[dt][elig].sort_values(ascending=False)
            w.loc[dt, chosen.index] = 1.0 / len(chosen)
    return w


def build_regime_sleeve(prices: pd.DataFrame) -> pd.DataFrame:
    r = prices.pct_change()
    tr126 = total_return(prices, 126)
    vol63 = realized_vol(r, 63)
    vol252 = realized_vol(r, 252)
    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    breadth = (tr126 > 0).mean(axis=1)
    spy_trend = tr126[spy]
    vol_ratio = vol63[spy] / vol252[spy]
    beta = beta_to_spy(r, spy, 126)

    rebals = prices.index[251::21]
    w = pd.DataFrame(0.0, index=rebals, columns=prices.columns)
    for dt in rebals:
        if dt not in tr126.index:
            continue
        risk_on = (spy_trend.loc[dt] > 0) and (breadth.loc[dt] >= 0.55) and (vol_ratio.loc[dt] <= 1.0)
        if risk_on:
            elig = (tr126.loc[dt] > 0) & (vol63.loc[dt] < vol252.loc[dt])
            elig = elig.fillna(False)
            ranked = tr126.loc[dt][elig].sort_values(ascending=False)
            chosen = list(ranked.head(3).index)
        else:
            def_score = pd.DataFrame({
                "tr": tr126.loc[dt],
                "vol": vol63.loc[dt],
                "beta": beta.loc[dt],
            })
            elig = (def_score["tr"] > 0) & np.isfinite(def_score["beta"])
            scored = def_score.loc[elig].assign(score=lambda x: x["tr"] - 0.5 * x["beta"] - 0.25 * x["vol"])
            chosen = list(scored.sort_values(["score", "tr"], ascending=False).head(2).index)
        if chosen:
            w.loc[dt, chosen] = 1.0 / len(chosen)
    return w


def build_corr_gate(prices: pd.DataFrame) -> pd.DataFrame:
    tr = total_return(prices, 126)
    vol = realized_vol(prices.pct_change(), 63)
    base = realized_vol(prices.pct_change(), 126)
    corr63 = corr_63(prices.pct_change())
    rebals = prices.index[125::21]
    w = pd.DataFrame(0.0, index=rebals, columns=prices.columns)
    for dt in rebals:
        if dt not in tr.index:
            continue
        corr_state = corr63.get(dt, np.nan)
        elig = (tr.loc[dt] > 0) & (vol.loc[dt] < base.loc[dt])
        elig = elig.fillna(False)
        if elig.any():
            ranked = tr.loc[dt][elig].sort_values(ascending=False)
            if np.isfinite(corr_state) and corr_state > 0.45:
                chosen = list(ranked.head(1).index)
            else:
                chosen = list(ranked.head(3).index)
            w.loc[dt, chosen] = 1.0 / len(chosen)
    return w


def evaluate(prices: pd.DataFrame, w: pd.DataFrame) -> dict:
    rets = prices.pct_change().fillna(0.0)
    port = pd.Series(0.0, index=prices.index)
    last = pd.Series(0.0, index=prices.columns)
    for dt in prices.index:
        if dt in w.index:
            last = w.loc[dt].fillna(0.0)
        port.loc[dt] = float((last * rets.loc[dt]).sum())
    eq = (1.0 + port).cumprod()
    return {
        "sharpe": sharpe(port),
        "max_dd": max_drawdown(eq),
        "cagr": float(eq.iloc[-1] ** (252.0 / max(1, len(eq))) - 1.0),
        "turnover": float(w.diff().abs().sum(axis=1).fillna(0.0).mean()),
        "avg_cash": float((1.0 - w.sum(axis=1)).clip(lower=0.0).mean()),
    }


def main() -> None:
    prices = load_prices().sort_index().copy()
    prices = prices.ffill()
    r = prices.pct_change()

    spy = "SPY" if "SPY" in prices.columns else prices.columns[0]
    tr126 = total_return(prices, 126)
    vol63 = realized_vol(r, 63)
    vol252 = realized_vol(r, 252)
    breadth = (tr126 > 0).mean(axis=1)
    vol_ratio = vol63[spy] / vol252[spy]
    corr63 = corr_63(r)

    state = pd.Series(index=prices.index, dtype="object")
    state[(tr126[spy] > 0) & (breadth >= 0.55) & (vol_ratio <= 1.0)] = "risk_on"
    state[(tr126[spy] <= 0) | (vol_ratio > 1.15) | (breadth < 0.45)] = "risk_off"
    state = state.fillna("transition")

    summaries = []
    for name, builder in {
        "baseline_vol_trend": build_baseline,
        "regime_sleeve": build_regime_sleeve,
        "corr_gate": build_corr_gate,
    }.items():
        w = builder(prices)
        m = evaluate(prices, w)
        m["strategy"] = name
        summaries.append(m)

    summary = pd.DataFrame(summaries).set_index("strategy").sort_values("sharpe", ascending=False)

    state_forward = []
    fwd = prices.pct_change(21).shift(-21)
    for label in ["risk_on", "transition", "risk_off"]:
        mask = state == label
        corr_slice = corr63.reindex(prices.index).loc[mask.reindex(prices.index, fill_value=False)]
        row = {
            "state": label,
            "count": int(mask.sum()),
            "avg_next_21d_spy": float(fwd[spy].loc[mask].mean()),
            "avg_next_21d_breadth": float(breadth.loc[mask].mean()),
            "avg_corr63": float(corr_slice.mean()),
        }
        state_forward.append(row)
    state_df = pd.DataFrame(state_forward)

    report = []
    report.append("# Regime State Scan (train only)")
    report.append("")
    report.append("## Universe")
    report.append(f"Tickers: {', '.join(prices.columns)}")
    report.append(f"Rows: {len(prices):,}; start={prices.index.min().date()}; end={prices.index.max().date()}")
    report.append("")
    report.append("## Regime Diagnostics")
    report.append(state_df.to_string(index=False))
    report.append("")
    report.append("## Candidate Comparison")
    report.append(summary.to_string())

    out_report = OUT_DIR / "regime_state_scan_train.md"
    out_report.write_text("\n".join(report), encoding="utf-8")
    out_csv = OUT_DIR / "regime_state_scan_metrics.csv"
    summary.to_csv(out_csv)

    print(json.dumps({
        "tickers": list(prices.columns),
        "summary_csv": str(out_csv),
        "report_md": str(out_report),
        "best_strategy": summary.index[0],
        "best_metrics": summary.iloc[0].to_dict(),
    }, indent=2))


if __name__ == "__main__":
    main()
