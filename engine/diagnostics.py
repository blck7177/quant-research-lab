from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd


# Named sub-periods for qualitative regime analysis within the train split.
# These cover the main macro regimes in 2000-2015.
NAMED_SUBPERIODS: list[dict] = [
    {"name": "dot_com_bust",      "start": "2000-01-01", "end": "2002-12-31"},
    {"name": "bull_2003_2007",    "start": "2003-01-01", "end": "2007-12-31"},
    {"name": "financial_crisis",  "start": "2008-01-01", "end": "2009-12-31"},
    {"name": "recovery_2010_2015","start": "2010-01-01", "end": "2015-12-31"},
]

BENCHMARK_TICKER = "SPY"
ANNUALIZATION_DAYS = 252
TOP_N_DRAWDOWNS = 5


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _sharpe(returns: pd.Series) -> float | None:
    r = returns.dropna()
    if len(r) < 2 or r.std() == 0:
        return None
    return float((r.mean() / r.std()) * math.sqrt(ANNUALIZATION_DAYS))


def _cagr(returns: pd.Series) -> float | None:
    r = returns.dropna()
    if r.empty:
        return None
    equity = (1 + r).cumprod()
    years = len(r) / ANNUALIZATION_DAYS
    if years <= 0:
        return None
    return float(equity.iloc[-1] ** (1 / years) - 1)


def _max_drawdown(returns: pd.Series) -> float | None:
    r = returns.dropna()
    if r.empty:
        return None
    equity = (1 + r).cumprod()
    dd = equity / equity.cummax() - 1
    return float(dd.min())


def _period_metrics(returns: pd.Series) -> dict:
    return {
        "sharpe": _sharpe(returns),
        "cagr": _cagr(returns),
        "max_drawdown": _max_drawdown(returns),
        "n_days": int(returns.dropna().shape[0]),
    }


def _load_returns(exp_dir: Path) -> pd.Series:
    df = pd.read_csv(exp_dir / "portfolio_returns.csv", index_col=0, parse_dates=True)
    s = df.iloc[:, 0].rename("returns")
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _load_equity(exp_dir: Path) -> pd.Series:
    df = pd.read_csv(exp_dir / "equity_curve.csv", index_col=0, parse_dates=True)
    s = df.iloc[:, 0].rename("equity")
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _load_turnover(exp_dir: Path) -> pd.Series:
    df = pd.read_csv(exp_dir / "turnover.csv", index_col=0, parse_dates=True)
    s = df.iloc[:, 0].rename("turnover")
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


# ---------------------------------------------------------------------------
# Level 0 diagnostic functions
# ---------------------------------------------------------------------------

def compute_subperiod_sharpe(returns: pd.Series) -> dict[str, Any]:
    """Compute Sharpe ratio across yearly buckets and named macro sub-periods."""
    result: dict[str, Any] = {}

    # Yearly
    yearly: dict[str, Any] = {}
    for year, grp in returns.groupby(returns.index.year):
        yearly[str(year)] = _period_metrics(grp)
    result["yearly"] = yearly

    # Named sub-periods
    named: dict[str, Any] = {}
    for sp in NAMED_SUBPERIODS:
        mask = (returns.index >= sp["start"]) & (returns.index <= sp["end"])
        sub = returns[mask]
        named[sp["name"]] = {
            "start": sp["start"],
            "end": sp["end"],
            **_period_metrics(sub),
        }
    result["named_periods"] = named

    return result


def compute_drawdown_table(returns: pd.Series, top_n: int = TOP_N_DRAWDOWNS) -> list[dict]:
    """Identify the top-N deepest drawdown events with duration and recovery info."""
    r = returns.dropna()
    if r.empty:
        return []

    equity = (1 + r).cumprod()
    running_max = equity.cummax()
    dd_series = equity / running_max - 1

    drawdowns: list[dict] = []
    in_drawdown = False
    peak_date: pd.Timestamp | None = None
    trough_date: pd.Timestamp | None = None
    trough_depth: float = 0.0

    dates = dd_series.index.tolist()
    vals = dd_series.tolist()

    for i, (date, val) in enumerate(zip(dates, vals)):
        if not in_drawdown:
            if val < 0:
                in_drawdown = True
                peak_date = dates[i - 1] if i > 0 else date
                trough_date = date
                trough_depth = val
        else:
            if val < trough_depth:
                trough_depth = val
                trough_date = date
            elif val == 0:
                # Recovered to new high
                recovery_date = date
                duration_days = int((recovery_date - peak_date).days)
                drawdowns.append(
                    {
                        "peak_date": str(peak_date.date()),
                        "trough_date": str(trough_date.date()),
                        "recovery_date": str(recovery_date.date()),
                        "depth": round(float(trough_depth), 4),
                        "duration_days": duration_days,
                        "recovered": True,
                    }
                )
                in_drawdown = False
                trough_depth = 0.0

    # Handle drawdown still open at end of period
    if in_drawdown and peak_date is not None and trough_date is not None:
        duration_days = int((dates[-1] - peak_date).days)
        drawdowns.append(
            {
                "peak_date": str(peak_date.date()),
                "trough_date": str(trough_date.date()),
                "recovery_date": None,
                "depth": round(float(trough_depth), 4),
                "duration_days": duration_days,
                "recovered": False,
            }
        )

    drawdowns.sort(key=lambda d: d["depth"])
    return drawdowns[:top_n]


def compute_benchmark_comparison(
    returns: pd.Series,
    data_root: Path,
    benchmark_ticker: str = BENCHMARK_TICKER,
) -> dict[str, Any]:
    """Compare strategy vs benchmark buy-and-hold over the same date range."""
    prices_path = data_root / "data" / "processed" / "prices.parquet"
    if not prices_path.exists():
        return {"error": f"prices.parquet not found: {prices_path}"}

    prices = pd.read_parquet(prices_path)
    prices.index = pd.to_datetime(prices.index)

    if benchmark_ticker not in prices.columns:
        return {"error": f"Ticker '{benchmark_ticker}' not found in dataset"}

    bm_prices = prices[benchmark_ticker].sort_index()

    # Align to strategy date range
    start = returns.index.min()
    end = returns.index.max()
    bm_prices = bm_prices.loc[(bm_prices.index >= start) & (bm_prices.index <= end)]
    bm_returns = bm_prices.pct_change().dropna()

    # Align on shared dates
    shared = returns.index.intersection(bm_returns.index)
    strat_r = returns.loc[shared]
    bm_r = bm_returns.loc[shared]

    strat_metrics = _period_metrics(strat_r)
    bm_metrics = _period_metrics(bm_r)

    return {
        "benchmark": benchmark_ticker,
        "period": {"start": str(start.date()), "end": str(end.date())},
        "strategy": strat_metrics,
        "benchmark_buy_hold": bm_metrics,
        "sharpe_alpha": (
            round(strat_metrics["sharpe"] - bm_metrics["sharpe"], 4)
            if strat_metrics["sharpe"] is not None and bm_metrics["sharpe"] is not None
            else None
        ),
        "cagr_alpha": (
            round(strat_metrics["cagr"] - bm_metrics["cagr"], 4)
            if strat_metrics["cagr"] is not None and bm_metrics["cagr"] is not None
            else None
        ),
    }


def compute_turnover_stats(turnover: pd.Series) -> dict[str, Any]:
    """Summarize turnover distribution."""
    t = turnover.dropna()
    if t.empty:
        return {"error": "No turnover data"}

    nonzero = t[t > 0]
    return {
        "mean_daily": round(float(t.mean()), 6),
        "median_daily": round(float(t.median()), 6),
        "max_daily": round(float(t.max()), 6),
        "std_daily": round(float(t.std()), 6),
        "mean_annualized": round(float(t.mean() * ANNUALIZATION_DAYS), 4),
        "pct_zero_turnover_days": round(float((t == 0).mean()), 4),
        "n_rebalance_days": int((t > 0).sum()),
        "avg_nonzero_turnover": round(float(nonzero.mean()), 6) if not nonzero.empty else None,
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_level0(exp_dir: Path, data_root: Path) -> dict[str, Any]:
    """Compute all Level 0 diagnostics for an experiment and write to exp_dir/diagnostics/.

    Args:
        exp_dir: Path to the experiment directory (e.g. experiments/exp_20260606T...)
        data_root: Project root directory (for loading benchmark data)

    Returns:
        Dict with status, diagnostics_dir, and a summary of computed modules
    """
    diag_dir = exp_dir / "diagnostics"
    diag_dir.mkdir(parents=True, exist_ok=True)

    result: dict[str, Any] = {
        "experiment_id": exp_dir.name,
        "diagnostics_dir": str(diag_dir),
        "modules": {},
    }
    errors: list[str] = []

    # Load artifacts
    try:
        returns = _load_returns(exp_dir)
    except Exception as e:
        result["status"] = "error"
        result["error"] = f"Cannot load portfolio_returns.csv: {e}"
        return result

    try:
        turnover = _load_turnover(exp_dir)
    except Exception as e:
        turnover = pd.Series(dtype=float)
        errors.append(f"turnover load failed: {e}")

    # 1. Subperiod Sharpe
    try:
        subperiod = compute_subperiod_sharpe(returns)
        (diag_dir / "subperiod_sharpe.json").write_text(
            json.dumps(subperiod, indent=2, sort_keys=True), encoding="utf-8"
        )
        result["modules"]["subperiod_sharpe"] = "ok"
    except Exception as e:
        errors.append(f"subperiod_sharpe: {e}")
        result["modules"]["subperiod_sharpe"] = f"error: {e}"

    # 2. Drawdown table
    try:
        dd_table = compute_drawdown_table(returns)
        (diag_dir / "drawdown_table.json").write_text(
            json.dumps(dd_table, indent=2), encoding="utf-8"
        )
        result["modules"]["drawdown_table"] = "ok"
    except Exception as e:
        errors.append(f"drawdown_table: {e}")
        result["modules"]["drawdown_table"] = f"error: {e}"

    # 3. Benchmark comparison
    try:
        bm = compute_benchmark_comparison(returns, data_root)
        (diag_dir / "benchmark_comparison.json").write_text(
            json.dumps(bm, indent=2, sort_keys=True), encoding="utf-8"
        )
        result["modules"]["benchmark_comparison"] = "ok"
    except Exception as e:
        errors.append(f"benchmark_comparison: {e}")
        result["modules"]["benchmark_comparison"] = f"error: {e}"

    # 4. Turnover stats
    try:
        to_stats = compute_turnover_stats(turnover)
        (diag_dir / "turnover_stats.json").write_text(
            json.dumps(to_stats, indent=2, sort_keys=True), encoding="utf-8"
        )
        result["modules"]["turnover_stats"] = "ok"
    except Exception as e:
        errors.append(f"turnover_stats: {e}")
        result["modules"]["turnover_stats"] = f"error: {e}"

    # Write index manifest
    manifest = {
        "experiment_id": exp_dir.name,
        "level": 0,
        "modules": result["modules"],
        "errors": errors,
        "files": [f.name for f in sorted(diag_dir.iterdir()) if f.is_file()],
    }
    (diag_dir / "diagnostics_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )

    result["status"] = "success" if not errors else "partial"
    result["errors"] = errors
    return result
