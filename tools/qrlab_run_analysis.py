from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.analysis_runner import run_analysis


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def main() -> dict:
    parser = argparse.ArgumentParser(
        description=(
            "Run an analysis script inside a train-only data sandbox.\n\n"
            "The script must live under research/analysis/ and must use\n"
            "'from qrlab_data import load_prices' to access data.\n"
            "Direct reads of data/processed or data/raw are blocked."
        )
    )
    parser.add_argument(
        "--script",
        required=True,
        help="Path to analysis script under research/analysis/ (relative to project root or absolute)",
    )
    parser.add_argument(
        "--split",
        default="train",
        help="Data split to expose (default: train). 'validation' and 'test' are not authorized.",
    )
    parser.add_argument(
        "--name",
        default=None,
        help=(
            "Name for this analysis run, used in the output directory name. "
            "Defaults to the script's stem."
        ),
    )
    args = parser.parse_args()

    script_path = Path(args.script)
    if not script_path.is_absolute():
        script_path = ROOT / script_path
    script_path = script_path.resolve()

    run_name = args.name or script_path.stem
    output_dir = ROOT / "research" / "outputs" / f"{run_name}_{_now()}"

    result = run_analysis(
        script_path=script_path,
        split=args.split,
        output_dir=output_dir,
    )

    return result


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True, default=str))
