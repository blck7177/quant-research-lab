"""
schemas.py — Canonical structure definitions for request, metrics, and experiment artifacts.

These are used as documentation and for runtime validation in tools/.
Not enforced with Pydantic intentionally (to keep dependencies minimal),
but the dict shapes here are the contract between engine and tools layers.
"""
from __future__ import annotations

from typing import TypedDict, Optional


# ---------------------------------------------------------------------------
# Backtest request schema
# ---------------------------------------------------------------------------

class BacktestRequest(TypedDict):
    """Schema for request.json written by qrlab_run_backtest."""
    name: str                  # experiment name, e.g. "regime_blend_iter1"
    strategy: str              # relative path to strategy file, e.g. "strategies/foo.py"
    dataset: str               # relative path to prices parquet
    split: str                 # "train" (Phase 1A only)
    hypothesis_file: Optional[str]   # relative path to hypothesis.md or None


# ---------------------------------------------------------------------------
# Metrics schema
# ---------------------------------------------------------------------------

class MetricsOutput(TypedDict):
    """Schema for metrics.json written by the backtest runner."""
    sharpe: Optional[float]
    cagr: Optional[float]
    max_drawdown: Optional[float]
    volatility: Optional[float]
    hit_rate: Optional[float]
    turnover: Optional[float]


METRICS_REQUIRED_FIELDS: tuple[str, ...] = (
    "sharpe",
    "cagr",
    "max_drawdown",
    "volatility",
    "hit_rate",
    "turnover",
)


# ---------------------------------------------------------------------------
# Experiment artifact directory schema
# ---------------------------------------------------------------------------

EXPERIMENT_ARTIFACT_SCHEMA: dict[str, str] = {
    "request.json":             "BacktestRequest — inputs to the run",
    "metrics.json":             "MetricsOutput — computed performance metrics",
    "report.md":                "Human-readable experiment report (7 required sections)",
    "hypothesis.md":            "Snapshot of hypothesis at time of run",
    "engine_hash.json":         "SHA-256 hash of engine/ at time of run",
    "validation_result.json":   "Result of qrlab_validate_report (status: success|incomplete|failed)",
    # Large data files — gitignored
    "equity_curve.csv":         "Daily portfolio equity (gitignored)",
    "portfolio_returns.csv":    "Daily portfolio returns (gitignored)",
    "weights.csv":              "Target weights per rebalance date (gitignored)",
    "turnover.csv":             "Per-date turnover (gitignored)",
    "strategy_snapshot.py":     "Copy of strategy file at run time (gitignored)",
    "config_snapshot.json":     "Snapshot of locked configs at run time (gitignored)",
    "data_manifest.json":       "Data provenance record (gitignored)",
}


# ---------------------------------------------------------------------------
# Experiment status values (state machine)
# ---------------------------------------------------------------------------

EXPERIMENT_STATUSES = (
    "created",       # experiment directory created, backtest not yet run
    "unvalidated",   # backtest succeeded, report not yet validated
    "incomplete",    # validate_report returned incomplete (TBD placeholders found)
    "success",       # validate_report returned success (all sections complete)
    "failed",        # backtest engine error
    "rejected",      # manually rejected by admin
)


# ---------------------------------------------------------------------------
# Validation result schema
# ---------------------------------------------------------------------------

class ValidationResult(TypedDict):
    """Schema for validation_result.json written by qrlab_validate_report."""
    status: str           # "success" | "incomplete" | "failed"
    experiment_id: str
    sections_found: list[str]
    sections_missing: list[str]
    placeholders_found: list[str]
    diagnostics_ok: bool


# ---------------------------------------------------------------------------
# Utility: validate a metrics dict against MetricsOutput contract
# ---------------------------------------------------------------------------

def validate_metrics(metrics: dict) -> list[str]:
    """Return a list of contract violations in a metrics dict.

    Returns empty list if the dict satisfies the MetricsOutput schema.
    """
    errors: list[str] = []
    for field in METRICS_REQUIRED_FIELDS:
        if field not in metrics:
            errors.append(f"missing required field: '{field}'")
        elif metrics[field] is not None and not isinstance(metrics[field], (int, float)):
            errors.append(f"field '{field}' must be float or None, got {type(metrics[field]).__name__}")
    return errors


def validate_request(request: dict) -> list[str]:
    """Return a list of contract violations in a backtest request dict."""
    errors: list[str] = []
    required = ("name", "strategy", "dataset", "split")
    for field in required:
        if field not in request:
            errors.append(f"missing required field: '{field}'")
    if request.get("split") not in (None, "train", "validation", "test"):
        errors.append(f"invalid split value: {request.get('split')!r}")
    if request.get("split") not in (None, "train"):
        errors.append("Phase 1A only permits split='train'")
    return errors
