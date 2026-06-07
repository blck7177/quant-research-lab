"""experiment_summary.py — Build and maintain experiments/summary.json.

summary.json is the mutable, agent-readable current-state view of all experiments.
It is separate from index.jsonl (which is the append-only creation log).

  index.jsonl  = audit trail / event log (never modified)
  summary.json = agent dashboard / state view (rebuilt as experiments progress)
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# System flag thresholds
# ---------------------------------------------------------------------------

DOT_COM_FAILURE_THRESHOLD = -0.3          # named period sharpe below this
RECOVERY_DEPENDENCY_HIGH = 0.8            # recovery_2010_2015 sharpe above this
RECOVERY_DEPENDENCY_DOT_COM_LOW = 0.0     # dot_com_bust sharpe below this
HIGH_REGIME_SENSITIVITY_SPREAD = 1.5      # max - min named-period sharpe above this


def _compute_system_flags(subperiod: dict) -> list[str]:
    """Derive system-generated diagnostic flags from subperiod_sharpe data."""
    flags: list[str] = []
    named = subperiod.get("named_periods", {})

    dot_com = named.get("dot_com_bust", {})
    recovery = named.get("recovery_2010_2015", {})

    dot_com_sharpe = dot_com.get("sharpe")
    recovery_sharpe = recovery.get("sharpe")

    if dot_com_sharpe is not None and dot_com_sharpe < DOT_COM_FAILURE_THRESHOLD:
        flags.append("dot_com_failure")

    if (
        recovery_sharpe is not None
        and dot_com_sharpe is not None
        and recovery_sharpe > RECOVERY_DEPENDENCY_HIGH
        and dot_com_sharpe < RECOVERY_DEPENDENCY_DOT_COM_LOW
    ):
        flags.append("recovery_period_dependency")

    # Spread across all named periods
    sharpes = [
        v.get("sharpe")
        for v in named.values()
        if v.get("sharpe") is not None
    ]
    if len(sharpes) >= 2:
        spread = max(sharpes) - min(sharpes)
        if spread > HIGH_REGIME_SENSITIVITY_SPREAD:
            flags.append("high_regime_sensitivity")

    return flags


def _worst_subperiod(subperiod: dict) -> tuple[str | None, float | None]:
    """Return (name, sharpe) of the named period with the lowest Sharpe."""
    named = subperiod.get("named_periods", {})
    worst_name: str | None = None
    worst_sharpe: float | None = None
    for name, data in named.items():
        s = data.get("sharpe")
        if s is None:
            continue
        if worst_sharpe is None or s < worst_sharpe:
            worst_sharpe = s
            worst_name = name
    return worst_name, worst_sharpe


def _placeholder_count(text: str) -> int:
    """Count placeholder tokens in report text."""
    pattern = r"\b(TBD|TODO|FIXME|placeholder|PLACEHOLDER)\b"
    return len(re.findall(pattern, text, re.IGNORECASE))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Per-experiment builder
# ---------------------------------------------------------------------------

def build_experiment_entry(exp_dir: Path) -> dict[str, Any]:
    """Build a summary dict for a single experiment directory."""
    exp_id = exp_dir.name
    entry: dict[str, Any] = {
        "exp_id": exp_id,
        "created_at": None,
        "strategy": None,
        "split": None,
        "experiment_name": None,
        "status": "unknown",
        "report_validated": False,
        "metrics": {
            "train_sharpe": None,
            "max_drawdown": None,
            "cagr": None,
            "turnover": None,
        },
        "diagnostics": {
            "available": False,
            "worst_subperiod": None,
            "worst_subperiod_sharpe": None,
            "system_flags": [],
            "agent_flags": [],
        },
        "report": {
            "available": False,
            "placeholder_count": None,
            "missing_sections": [],
        },
        "validation": {
            "issues": [],
        },
        "decision": None,
        "last_updated_at": _now(),
    }

    # --- request.json ---
    request_path = exp_dir / "request.json"
    if request_path.exists():
        try:
            req = json.loads(request_path.read_text(encoding="utf-8"))
            entry["created_at"] = req.get("created_at")
            entry["strategy"] = req.get("strategy")
            entry["split"] = req.get("split")
            entry["experiment_name"] = req.get("experiment_name")
        except Exception:
            pass

    # --- error.json → failed ---
    error_path = exp_dir / "error.json"
    if error_path.exists():
        entry["status"] = "failed"
        return entry

    # --- metrics.json ---
    metrics_path = exp_dir / "metrics.json"
    if metrics_path.exists():
        try:
            m = json.loads(metrics_path.read_text(encoding="utf-8"))
            entry["metrics"]["train_sharpe"] = m.get("sharpe")
            entry["metrics"]["max_drawdown"] = m.get("max_drawdown")
            entry["metrics"]["cagr"] = m.get("cagr")
            entry["metrics"]["turnover"] = m.get("turnover")
        except Exception:
            pass
        # Has metrics but not yet validated
        entry["status"] = "unvalidated"
    else:
        # No metrics and no error: experiment was created but backtest never finished
        entry["status"] = "created"
        return entry

    # --- diagnostics ---
    subperiod_path = exp_dir / "diagnostics" / "subperiod_sharpe.json"
    if subperiod_path.exists():
        try:
            subperiod = json.loads(subperiod_path.read_text(encoding="utf-8"))
            worst_name, worst_sharpe = _worst_subperiod(subperiod)
            system_flags = _compute_system_flags(subperiod)
            entry["diagnostics"]["available"] = True
            entry["diagnostics"]["worst_subperiod"] = worst_name
            entry["diagnostics"]["worst_subperiod_sharpe"] = worst_sharpe
            entry["diagnostics"]["system_flags"] = system_flags
        except Exception:
            pass

    # --- report.md ---
    report_path = exp_dir / "report.md"
    if report_path.exists():
        try:
            text = report_path.read_text(encoding="utf-8")
            entry["report"]["available"] = True
            entry["report"]["placeholder_count"] = _placeholder_count(text)
        except Exception:
            pass

    # --- validation_result.json ---
    val_path = exp_dir / "validation_result.json"
    if val_path.exists():
        try:
            val = json.loads(val_path.read_text(encoding="utf-8"))
            val_status = val.get("status", "unknown")
            entry["status"] = val_status
            entry["report_validated"] = val_status == "success"
            entry["validation"]["issues"] = val.get("issues", [])

            # Collect missing sections from sections_checked
            missing = [
                sec
                for sec, info in val.get("sections_checked", {}).items()
                if not info.get("passed", False)
            ]
            entry["report"]["missing_sections"] = missing
        except Exception:
            pass

    # Preserve any existing agent_flags from prior summary entry if rebuilding
    # (caller must merge these in if needed)

    return entry


# ---------------------------------------------------------------------------
# Summary builder / updater
# ---------------------------------------------------------------------------

def build_summary(experiments_root: Path, existing: dict | None = None) -> dict[str, Any]:
    """Scan all experiment directories and build a complete summary.

    Args:
        experiments_root: Path to the experiments/ directory.
        existing: Optional existing summary dict to preserve agent_flags and
                  decision fields from (they are never overwritten by rebuild).

    Returns:
        summary dict ready to be written as summary.json.
    """
    existing_experiments = (existing or {}).get("experiments", {})

    exp_dirs = sorted(
        [d for d in experiments_root.iterdir() if d.is_dir() and d.name.startswith("exp_")],
        key=lambda d: d.name,
    )

    experiments: dict[str, Any] = {}
    for exp_dir in exp_dirs:
        entry = build_experiment_entry(exp_dir)
        exp_id = entry["exp_id"]

        # Preserve agent-authored fields that should survive a rebuild
        if exp_id in existing_experiments:
            prev = existing_experiments[exp_id]
            # Preserve agent_flags (agent-authored, not system-computed)
            entry["diagnostics"]["agent_flags"] = prev.get("diagnostics", {}).get(
                "agent_flags", []
            )
            # Preserve decision (agent judgment)
            if entry["decision"] is None:
                entry["decision"] = prev.get("decision")

        experiments[exp_id] = entry

    return {
        "version": 1,
        "updated_at": _now(),
        "experiments": experiments,
    }


def update_experiment(experiments_root: Path, exp_id: str) -> dict[str, Any]:
    """Rebuild the summary entry for a single experiment and update summary.json.

    Returns the updated summary dict.
    """
    summary_path = experiments_root / "summary.json"
    existing: dict[str, Any] = {}
    if summary_path.exists():
        try:
            existing = json.loads(summary_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    exp_dir = experiments_root / exp_id
    if not exp_dir.exists():
        raise FileNotFoundError(f"Experiment directory not found: {exp_dir}")

    entry = build_experiment_entry(exp_dir)

    # Preserve agent-authored fields
    prev = existing.get("experiments", {}).get(exp_id, {})
    entry["diagnostics"]["agent_flags"] = prev.get("diagnostics", {}).get(
        "agent_flags", []
    )
    if entry["decision"] is None:
        entry["decision"] = prev.get("decision")

    if "experiments" not in existing:
        existing["experiments"] = {}
    existing["experiments"][exp_id] = entry
    existing["updated_at"] = _now()
    existing.setdefault("version", 1)

    summary_path.write_text(
        json.dumps(existing, indent=2, sort_keys=True), encoding="utf-8"
    )
    return existing


def write_summary(experiments_root: Path, summary: dict) -> Path:
    """Write summary dict to experiments/summary.json and return the path."""
    path = experiments_root / "summary.json"
    path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_summary(experiments_root: Path) -> dict[str, Any]:
    """Load summary.json if it exists, otherwise return empty structure."""
    path = experiments_root / "summary.json"
    if not path.exists():
        return {"version": 1, "updated_at": None, "experiments": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def get_incomplete_experiments(
    experiments_root: Path, recent_n: int | None = None
) -> list[dict[str, Any]]:
    """Return list of experiment entries with status != success/failed/rejected.

    Args:
        experiments_root: Path to the experiments/ directory.
        recent_n: If set, only return the most recent N non-terminal experiments.

    Returns:
        List of experiment entries sorted by exp_id descending (most recent first).
    """
    summary = load_summary(experiments_root)
    incomplete = [
        entry
        for entry in summary.get("experiments", {}).values()
        if entry.get("status") not in {"success", "failed", "rejected", "created", "unknown"}
    ]
    # Sort most-recent first (exp_id is timestamp-based)
    incomplete.sort(key=lambda e: e.get("exp_id", ""), reverse=True)
    if recent_n is not None:
        incomplete = incomplete[:recent_n]
    return incomplete
