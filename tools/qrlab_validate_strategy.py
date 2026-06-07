from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", required=True)
    args = parser.parse_args()

    strategy_path = Path(args.strategy)

    if not strategy_path.exists():
        return {
            "status": "error",
            "error_type": "file_not_found",
            "message": f"Strategy file not found: {strategy_path}",
            "debug_hint": "Create the strategy file under strategies/ before validating.",
        }

    parts = strategy_path.parts
    if not (parts[0] == "strategies" or (len(parts) > 1 and parts[-2] == "strategies")):
        if "strategies" not in str(strategy_path):
            return {
                "status": "error",
                "error_type": "permission_error",
                "message": "Strategy must be under strategies/.",
                "debug_hint": "Move the strategy file into the strategies/ directory.",
            }

    try:
        spec = importlib.util.spec_from_file_location("agent_strategy", strategy_path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
    except Exception as e:
        import traceback
        return {
            "status": "error",
            "error_type": "import_error",
            "message": str(e),
            "traceback": traceback.format_exc(),
            "debug_hint": "Fix syntax or import errors in the strategy file.",
        }

    if not hasattr(module, "generate_weights"):
        return {
            "status": "error",
            "error_type": "contract_error",
            "message": "Strategy must define generate_weights(context).",
            "debug_hint": "Add: def generate_weights(context) -> pd.DataFrame: ...",
        }

    return {
        "status": "success",
        "strategy": str(strategy_path),
        "contract": "generate_weights(context) found",
    }


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True))
    except Exception as e:
        print(json.dumps({
            "status": "error",
            "error_type": "unhandled_exception",
            "message": str(e),
        }, indent=2, sort_keys=True))
