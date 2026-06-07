from __future__ import annotations

from pathlib import Path
import json
import shutil
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def create_experiment(root: str | Path, request: dict) -> tuple[str, Path]:
    root = Path(root)
    exp_root = root / "experiments"
    exp_root.mkdir(parents=True, exist_ok=True)

    base_id = f"exp_{_now()}"
    experiment_id = base_id
    exp_dir = exp_root / experiment_id
    counter = 1

    while exp_dir.exists():
        experiment_id = f"{base_id}_{counter}"
        exp_dir = exp_root / experiment_id
        counter += 1

    exp_dir.mkdir(parents=True, exist_ok=False)

    write_json(exp_dir / "request.json", request)

    index_path = exp_root / "index.jsonl"
    with index_path.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {"experiment_id": experiment_id, "created_at": _now(), **request},
                default=str,
            )
            + "\n"
        )

    return experiment_id, exp_dir


def write_json(path: str | Path, obj: dict) -> None:
    Path(path).write_text(
        json.dumps(obj, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )


def snapshot_file(src: str | Path, dst: str | Path) -> None:
    src = Path(src)
    dst = Path(dst)
    if src.exists():
        shutil.copy2(src, dst)


def write_report_template(path: str | Path, status: str) -> None:
    content = f"""# Experiment Report

## Status

{status}

## Research Question

TBD

## Sources Reviewed

TBD

## Hypothesis

TBD

## Economic Intuition

TBD

## Data Used

TBD

## Strategy Logic

TBD

## Backtest Setup

TBD

## Results

TBD

## Baseline Comparison

TBD

## Diagnostics Summary

TBD

## Debugging Notes

TBD

## Leakage Check

TBD

## Overfitting Risk

TBD

## Failure Modes

TBD

## Next Iteration

TBD
"""
    Path(path).write_text(content, encoding="utf-8")
