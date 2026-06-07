"""qrlab_summarize_experiment — Build and query experiment summary state.

Modes:
  --all                      Rebuild experiments/summary.json from all experiments.
  --exp-id <id>              Update/show summary for a single experiment.
  --status <value>           Filter by status (e.g. incomplete, unvalidated, success).
  --recent <n>               Limit to the most recent N experiments (with --status).
  (no args)                  List all experiments from index.jsonl (legacy mode).

Output is always JSON to stdout.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))
from engine.experiment_summary import (
    build_summary,
    get_incomplete_experiments,
    load_summary,
    update_experiment,
    write_summary,
)


def _print(obj: dict | list) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True))


def main() -> dict | list:
    parser = argparse.ArgumentParser(
        description="Build and query the experiment summary state."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Rebuild experiments/summary.json from all experiment directories.",
    )
    parser.add_argument(
        "--exp-id",
        default=None,
        metavar="EXP_ID",
        help="Update and show summary for a single experiment.",
    )
    parser.add_argument(
        "--status",
        default=None,
        metavar="STATUS",
        help=(
            "Filter experiments by status. "
            "Values: success, incomplete, unvalidated, failed, rejected, created, unknown. "
            "Use 'incomplete' to find experiments needing attention "
            "(covers both incomplete and unvalidated)."
        ),
    )
    parser.add_argument(
        "--recent",
        type=int,
        default=None,
        metavar="N",
        help="Limit results to the N most recent experiments (used with --status).",
    )
    # Legacy arg kept for backward compatibility
    parser.add_argument(
        "--experiment",
        default=None,
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args()

    exp_root = ROOT / "experiments"

    if not exp_root.exists():
        return {
            "status": "error",
            "error_type": "file_not_found",
            "message": "experiments/ directory not found.",
        }

    # ------------------------------------------------------------------
    # Mode 1: --all → rebuild summary.json
    # ------------------------------------------------------------------
    if args.all:
        existing = load_summary(exp_root)
        summary = build_summary(exp_root, existing=existing)
        write_summary(exp_root, summary)

        counts: dict[str, int] = {}
        for entry in summary["experiments"].values():
            s = entry.get("status", "unknown")
            counts[s] = counts.get(s, 0) + 1

        return {
            "status": "success",
            "mode": "rebuild_all",
            "summary_path": str(exp_root / "summary.json"),
            "total_experiments": len(summary["experiments"]),
            "status_counts": counts,
            "updated_at": summary["updated_at"],
        }

    # ------------------------------------------------------------------
    # Mode 2: --exp-id → update and show single experiment
    # ------------------------------------------------------------------
    if args.exp_id:
        try:
            updated_summary = update_experiment(exp_root, args.exp_id)
        except FileNotFoundError as e:
            return {
                "status": "error",
                "error_type": "file_not_found",
                "message": str(e),
            }
        entry = updated_summary["experiments"].get(args.exp_id, {})
        return {
            "status": "success",
            "mode": "single_experiment",
            "experiment": entry,
        }

    # ------------------------------------------------------------------
    # Mode 3: --status → filter query (uses existing summary.json)
    # ------------------------------------------------------------------
    if args.status is not None:
        summary = load_summary(exp_root)

        # "incomplete" as a convenience alias covers both incomplete and unvalidated
        if args.status == "incomplete":
            matched = [
                entry
                for entry in summary.get("experiments", {}).values()
                if entry.get("status") in {"incomplete", "unvalidated"}
            ]
        else:
            matched = [
                entry
                for entry in summary.get("experiments", {}).values()
                if entry.get("status") == args.status
            ]

        # Sort most-recent first
        matched.sort(key=lambda e: e.get("exp_id", ""), reverse=True)

        if args.recent is not None:
            matched = matched[: args.recent]

        return {
            "status": "success",
            "mode": "filter",
            "filter_status": args.status,
            "count": len(matched),
            "experiments": matched,
        }

    # ------------------------------------------------------------------
    # Legacy mode / --experiment → show index.jsonl or single experiment
    # (kept for backward compatibility)
    # ------------------------------------------------------------------
    experiment_id = args.experiment

    if experiment_id is None:
        index_path = exp_root / "index.jsonl"
        if not index_path.exists() or index_path.stat().st_size == 0:
            return {"status": "success", "experiments": [], "count": 0}

        records = []
        for line in index_path.read_text(encoding="utf-8").strip().splitlines():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

        return {"status": "success", "experiments": records, "count": len(records)}

    exp_dir = exp_root / experiment_id
    if not exp_dir.exists():
        return {
            "status": "error",
            "error_type": "file_not_found",
            "message": f"Experiment not found: {exp_dir}",
        }

    metrics_path = exp_dir / "metrics.json"
    error_path = exp_dir / "error.json"
    report_path = exp_dir / "report.md"

    output: dict = {
        "status": "success",
        "experiment": experiment_id,
        "path": str(exp_dir),
        "has_metrics": metrics_path.exists(),
        "has_error": error_path.exists(),
        "has_report": report_path.exists(),
    }

    if metrics_path.exists():
        output["metrics"] = json.loads(metrics_path.read_text(encoding="utf-8"))

    if error_path.exists():
        output["error"] = json.loads(error_path.read_text(encoding="utf-8"))

    return output


if __name__ == "__main__":
    try:
        _print(main())
    except Exception as e:
        import traceback

        _print(
            {
                "status": "error",
                "error_type": "unhandled_exception",
                "message": str(e),
                "traceback": traceback.format_exc(),
            }
        )
