from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.diagnostics import run_level0


def main() -> dict:
    parser = argparse.ArgumentParser(
        description=(
            "Run Level 0 diagnostics on a completed experiment.\n\n"
            "Writes to experiments/<id>/diagnostics/:\n"
            "  subperiod_sharpe.json, drawdown_table.json,\n"
            "  benchmark_comparison.json, turnover_stats.json,\n"
            "  diagnostics_manifest.json"
        )
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--experiment-id",
        help="Experiment ID (e.g. exp_20260606T024131Z), resolved under experiments/",
    )
    group.add_argument(
        "--experiment-dir",
        help="Absolute or relative path to the experiment directory",
    )
    args = parser.parse_args()

    if args.experiment_id:
        exp_dir = ROOT / "experiments" / args.experiment_id
    else:
        exp_dir = Path(args.experiment_dir)
        if not exp_dir.is_absolute():
            exp_dir = ROOT / exp_dir

    if not exp_dir.exists():
        return {
            "status": "error",
            "error": f"Experiment directory not found: {exp_dir}",
            "error_type": "experiment_not_found",
        }

    metrics_path = exp_dir / "metrics.json"
    if not metrics_path.exists():
        return {
            "status": "error",
            "error": (
                f"No metrics.json in {exp_dir}. "
                "Run qrlab_run_backtest first."
            ),
            "error_type": "metrics_missing",
        }

    return run_level0(exp_dir=exp_dir, data_root=ROOT)


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True, default=str))
