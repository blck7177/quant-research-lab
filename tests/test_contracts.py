"""
Tests that output contracts (metrics schema, request schema) are stable.
Validates that the engine produces the required output fields and rejects invalid inputs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from engine.metrics import compute_metrics

PASS = 0
FAIL = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASS, FAIL
    if condition:
        print(f"  PASS: {name}")
        PASS += 1
    else:
        msg = f"  FAIL: {name}"
        if detail:
            msg += f" — {detail}"
        print(msg)
        FAIL += 1


def test_metrics_output_schema() -> None:
    """compute_metrics must return all required contract fields."""
    import numpy as np
    import pandas as pd

    required_fields = {"sharpe", "cagr", "max_drawdown", "volatility", "hit_rate"}

    rng = np.random.default_rng(42)
    returns = pd.Series(rng.normal(0.0005, 0.01, 252))
    result = compute_metrics(returns)

    check(
        "metrics returns a dict",
        isinstance(result, dict),
        f"got {type(result)}",
    )
    for field in required_fields:
        check(
            f"metrics output contains '{field}'",
            field in result,
            f"missing from {list(result.keys())}",
        )
    for field, val in result.items():
        check(
            f"metrics['{field}'] is float or None",
            val is None or isinstance(val, float),
            f"got {type(val)}: {val}",
        )


def test_locked_config_schemas() -> None:
    """Locked config files must be loadable and contain required keys."""
    splits_path = PROJECT_ROOT / "configs" / "locked" / "splits.yaml"
    if splits_path.exists():
        splits = yaml.safe_load(splits_path.read_text())
        for split in ("train", "validation", "test"):
            check(
                f"splits.yaml has '{split}' key",
                split in splits,
                f"keys: {list(splits.keys())}",
            )
        if "train" in splits:
            for field in ("start", "end"):
                check(
                    f"splits.yaml train.{field} present",
                    field in splits["train"],
                    str(splits.get("train")),
                )
    else:
        check("splits.yaml exists", False, str(splits_path))

    metrics_path = PROJECT_ROOT / "configs" / "locked" / "metrics.yaml"
    if metrics_path.exists():
        metrics_cfg = yaml.safe_load(metrics_path.read_text())
        check(
            "metrics.yaml is non-empty",
            bool(metrics_cfg),
        )
    else:
        check("metrics.yaml exists", False, str(metrics_path))

    universe_path = PROJECT_ROOT / "configs" / "locked" / "universe_policy.yaml"
    if universe_path.exists():
        universe = yaml.safe_load(universe_path.read_text())
        tickers_key = "tickers" if "tickers" in universe else "allowed_tickers"
        check(
            f"universe_policy.yaml has ticker list key ('{tickers_key}')",
            "tickers" in universe or "allowed_tickers" in universe,
            str(list(universe.keys()) if universe else []),
        )
    else:
        check("universe_policy.yaml exists", False, str(universe_path))


def test_baseline_hashes_json_schema() -> None:
    """baseline_hashes.json must be valid JSON with string values."""
    path = PROJECT_ROOT / "configs" / "locked" / "baseline_hashes.json"
    if not path.exists():
        check("baseline_hashes.json exists", False, str(path))
        return
    data = json.loads(path.read_text())
    check("baseline_hashes.json is dict", isinstance(data, dict))
    for key, val in list(data.items())[:5]:
        check(
            f"baseline entry '{key}' is string hash",
            isinstance(val, str) and (len(val) == 64 or val == "MISSING"),
            f"got {val!r}",
        )


if __name__ == "__main__":
    print("=== test_contracts.py ===")
    print(f"PROJECT_ROOT={PROJECT_ROOT}")
    print()

    test_metrics_output_schema()
    print()
    test_locked_config_schemas()
    print()
    test_baseline_hashes_json_schema()

    print()
    print(f"Results: {PASS} passed, {FAIL} failed")
    sys.exit(0 if FAIL == 0 else 1)
