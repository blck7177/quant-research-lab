from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.report_validator import validate_report, apply_validation


def main() -> dict:
    parser = argparse.ArgumentParser(
        description=(
            "Validate an experiment's report.md for completeness.\n\n"
            "Checks:\n"
            "  - All required sections are present and filled\n"
            "  - No TBD / TODO / placeholder text remains\n"
            "  - Level 0 diagnostics are present and complete\n\n"
            "Updates report.md ## Status and writes validation_result.json."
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
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run validation but do not modify report.md or write validation_result.json",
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

    validation = validate_report(exp_dir)

    if not args.dry_run:
        apply_validation(exp_dir, validation)
        validation["applied"] = True
    else:
        validation["applied"] = False
        validation["dry_run"] = True

    return validation


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True, default=str))
