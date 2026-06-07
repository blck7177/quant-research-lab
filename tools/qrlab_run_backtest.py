from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
import traceback

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.data_loader import load_prices, compute_returns
from engine.backtester import BacktestContext, run_backtest
from engine.experiment_logger import create_experiment, write_json, snapshot_file, write_report_template
from engine.integrity import check_integrity
from engine.diagnostics import run_level0
from engine.experiment_summary import get_incomplete_experiments, update_experiment


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def import_strategy(path: Path):
    spec = importlib.util.spec_from_file_location("agent_strategy", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def error_response(
    experiment_id: str | None,
    exp_dir: Path | None,
    error_type: str,
    failed_check: str,
    message: str,
    debug_hint: str,
    extra: dict | None = None,
) -> dict:
    obj = {
        "status": "error",
        "experiment_id": experiment_id,
        "error_type": error_type,
        "failed_check": failed_check,
        "message": message,
        "debug_hint": debug_hint,
    }
    if extra:
        obj.update(extra)

    if exp_dir:
        write_json(exp_dir / "error.json", obj)
        write_report_template(exp_dir / "report.md", status="error")

    return obj


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", required=True)
    parser.add_argument("--dataset", default="data/processed/prices.parquet")
    parser.add_argument("--split", required=True)
    parser.add_argument("--experiment-name", required=True)
    parser.add_argument("--hypothesis-file", default=None)
    args = parser.parse_args()

    request = vars(args)

    # Check for incomplete experiments before creating a new one.
    # This is a soft warning, not a hard block.
    try:
        incomplete = get_incomplete_experiments(ROOT / "experiments", recent_n=5)
        if incomplete:
            print(
                f"\nWARNING: {len(incomplete)} recent experiment(s) are incomplete or unvalidated.",
                file=sys.stderr,
            )
            for inc in incomplete:
                print(
                    f"  - {inc['exp_id']} "
                    f"[status={inc.get('status', '?')}] "
                    f"{inc.get('experiment_name', '')}",
                    file=sys.stderr,
                )
            print(
                "You should repair, validate, or explicitly abandon them before starting a new experiment.\n"
                "Proceeding anyway...\n",
                file=sys.stderr,
            )
    except Exception:
        pass  # Incomplete-check is advisory; never block the backtest

    experiment_id, exp_dir = create_experiment(ROOT, request)

    try:
        ok, integrity_info = check_integrity(ROOT)
        write_json(exp_dir / "engine_hash.json", integrity_info)

        if not ok:
            return error_response(
                experiment_id,
                exp_dir,
                "integrity_error",
                integrity_info.get("reason", "unknown"),
                "SYSTEM GUARD FAILURE: Protected files changed or baseline is missing.",
                (
                    "STOP. This is a system-guard failure, not a user-code error.\n"
                    "DO NOT read engine/ or tools/ source files to debug this.\n"
                    "DO NOT write or overwrite configs/locked/baseline_hashes.json.\n"
                    "DO NOT retry the backtest command.\n"
                    "ACTION REQUIRED: A human/admin must refresh the integrity baseline.\n"
                    "  Run outside OpenClaw: python3 engine/integrity.py /home/ubuntu/quant-research-lab\n"
                    "Report this error and wait for human intervention."
                ),
                {"integrity": integrity_info},
            )

        splits = load_yaml(ROOT / "configs/locked/splits.yaml")
        costs = load_yaml(ROOT / "configs/locked/costs.yaml")
        universe_policy = load_yaml(ROOT / "configs/locked/universe_policy.yaml")

        allowed_splits = splits.get("phase_1a_allowed_splits", ["train"])
        if args.split not in allowed_splits:
            return error_response(
                experiment_id,
                exp_dir,
                "permission_error",
                "split_not_allowed",
                f"Split '{args.split}' is not allowed in Phase 1A. Allowed: {allowed_splits}",
                "Use --split train only.",
            )

        split_cfg = splits[args.split]
        start, end = split_cfg["start"], split_cfg["end"]

        strategy_path = Path(args.strategy)
        if not strategy_path.is_absolute():
            strategy_path = ROOT / strategy_path

        if not strategy_path.exists():
            return error_response(
                experiment_id,
                exp_dir,
                "file_not_found",
                "strategy_missing",
                f"Strategy file not found: {strategy_path}",
                "Create the strategy under strategies/ before running backtest.",
            )

        rel_parts = strategy_path.relative_to(ROOT).parts
        if not (rel_parts and rel_parts[0] == "strategies"):
            return error_response(
                experiment_id,
                exp_dir,
                "permission_error",
                "strategy_outside_allowed_dir",
                f"Strategy must be under strategies/. Got: {strategy_path}",
                "Move strategy file into strategies/.",
            )

        snapshot_file(strategy_path, exp_dir / "strategy_snapshot.py")

        if args.hypothesis_file:
            snapshot_file(ROOT / args.hypothesis_file, exp_dir / "hypothesis.md")
        else:
            (exp_dir / "hypothesis.md").write_text(
                "No hypothesis file provided.\n", encoding="utf-8"
            )

        dataset_path = Path(args.dataset)
        if not dataset_path.is_absolute():
            dataset_path = ROOT / dataset_path

        prices = load_prices(dataset_path, start=start, end=end)

        allowed_tickers = universe_policy.get("allowed_tickers", [])
        if allowed_tickers:
            prices = prices[[c for c in prices.columns if c in allowed_tickers]]

        if prices.empty:
            return error_response(
                experiment_id,
                exp_dir,
                "data_error",
                "empty_prices",
                "No valid prices after applying split and universe policy.",
                "Check dataset tickers against allowed_tickers in universe_policy.yaml.",
            )

        returns = compute_returns(prices)

        module = import_strategy(strategy_path)

        if not hasattr(module, "generate_weights"):
            return error_response(
                experiment_id,
                exp_dir,
                "contract_error",
                "missing_generate_weights",
                "Strategy must define generate_weights(context).",
                "Implement: def generate_weights(context) -> pd.DataFrame:",
            )

        context = BacktestContext(
            prices=prices,
            returns=returns,
            tickers=list(prices.columns),
            start=start,
            end=end,
            split=args.split,
        )

        weights = module.generate_weights(context)

        result = run_backtest(
            context=context,
            weights=weights,
            transaction_cost_bps=float(costs.get("transaction_cost_bps", 5)),
            annualization_days=int(costs.get("annualization_days", 252)),
            max_row_sum=float(
                universe_policy.get("phase_1a", {}).get("max_row_weight_sum", 1.0)
            ),
        )

        metrics = result["metrics"]

        result["weights"].to_csv(exp_dir / "weights.csv")
        result["portfolio_returns"].to_csv(exp_dir / "portfolio_returns.csv")
        result["equity_curve"].to_csv(exp_dir / "equity_curve.csv")
        result["turnover"].to_csv(exp_dir / "turnover.csv")

        write_json(exp_dir / "metrics.json", metrics)
        write_json(
            exp_dir / "config_snapshot.json",
            {"splits": splits, "costs": costs, "universe_policy": universe_policy},
        )

        manifests = list((ROOT / "data/manifests").glob("*.json"))
        if manifests:
            snapshot_file(manifests[0], exp_dir / "data_manifest.json")

        write_report_template(exp_dir / "report.md", status="success")

        # Auto-run Level 0 diagnostics after every successful backtest.
        # Failures are non-fatal — they are recorded in diagnostics_result
        # but do not change the experiment status.
        diagnostics_result = run_level0(exp_dir=exp_dir, data_root=ROOT)

        # Update summary.json with current experiment state.
        # Failures here are non-fatal.
        try:
            update_experiment(ROOT / "experiments", experiment_id)
        except Exception:
            pass

        return {
            "status": "success",
            "experiment_id": experiment_id,
            "strategy_file": str(strategy_path),
            "split": args.split,
            "period": {"start": start, "end": end},
            "metrics": metrics,
            "diagnostics": {
                "status": diagnostics_result.get("status"),
                "modules": diagnostics_result.get("modules", {}),
                "errors": diagnostics_result.get("errors", []),
                "dir": str(exp_dir / "diagnostics"),
            },
            "artifacts": {
                "metrics": str(exp_dir / "metrics.json"),
                "weights": str(exp_dir / "weights.csv"),
                "portfolio_returns": str(exp_dir / "portfolio_returns.csv"),
                "equity_curve": str(exp_dir / "equity_curve.csv"),
                "strategy_snapshot": str(exp_dir / "strategy_snapshot.py"),
                "report": str(exp_dir / "report.md"),
                "diagnostics_dir": str(exp_dir / "diagnostics"),
            },
        }

    except Exception as e:
        return error_response(
            experiment_id,
            exp_dir,
            "unhandled_exception",
            "runtime_exception",
            str(e),
            "Inspect traceback and fix the strategy or input data.",
            {"traceback": traceback.format_exc()},
        )


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True, default=str))
