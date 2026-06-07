from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parent.parent

# Patterns that indicate direct filesystem access to raw/processed data.
# These are string-literal heuristics — not a hard sandbox, but a practical guardrail.
# See DATA_ACCESS_PROTOCOL.md for the rationale and known bypass limitations.
FORBIDDEN_PATTERNS: list[str] = [
    r"""["'](\.\.\/)*data\/raw""",
    r"""["'](\.\.\/)*data\/processed""",
    r"""read_parquet\s*\(\s*["'].*data\/(raw|processed)""",
    r"""read_csv\s*\(\s*["'].*data\/(raw|processed)""",
    r"""open\s*\(\s*["'].*data\/(raw|processed)""",
    r"""["\']\/home\/ubuntu\/quant-research-lab\/data\/""",
    r"""Path\s*\(\s*["'].*data\/(raw|processed)""",
]

# Splits that require explicit authorization (i.e., must not be used in analysis).
RESTRICTED_SPLITS: frozenset[str] = frozenset({"validation", "test"})


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def static_scan(script_path: Path) -> list[dict]:
    """Scan an analysis script for forbidden direct-path data access patterns.

    Returns a list of violation dicts (empty = passed).
    This is a string-literal scanner — see DATA_ACCESS_PROTOCOL.md for limitations.
    """
    source = script_path.read_text(encoding="utf-8")
    violations: list[dict] = []

    for pattern in FORBIDDEN_PATTERNS:
        for m in re.finditer(pattern, source, flags=re.IGNORECASE):
            line_no = source[: m.start()].count("\n") + 1
            violations.append(
                {
                    "pattern": pattern,
                    "match": m.group(0)[:120],
                    "line": line_no,
                }
            )

    return violations


def _materialize_bundle(
    split_cfg: dict,
    prices_src: Path,
    bundle_dir: Path,
    split_name: str,
) -> dict:
    """Write a train-only parquet bundle into bundle_dir.

    Returns the bundle manifest dict.
    """
    bundle_dir.mkdir(parents=True, exist_ok=True)

    prices = pd.read_parquet(prices_src)
    prices.index = pd.to_datetime(prices.index)
    prices = prices.sort_index()

    start = split_cfg.get("start")
    end = split_cfg.get("end")
    if start:
        prices = prices.loc[prices.index >= pd.Timestamp(start)]
    if end:
        prices = prices.loc[prices.index <= pd.Timestamp(end)]

    prices = prices.ffill().dropna(how="all")
    prices.to_parquet(bundle_dir / "prices.parquet")

    manifest = {
        "split": split_name,
        "start": str(start),
        "end": str(end),
        "rows": int(len(prices)),
        "tickers": list(prices.columns),
        "created_at": _now(),
        "source_hash": _hash_file(prices_src),
    }
    (bundle_dir / "bundle_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return manifest


def _write_run_manifest(
    output_dir: Path,
    result: dict,
    script_hash: str,
    bundle_manifest: dict,
) -> None:
    manifest = {
        "script": result.get("script"),
        "script_hash": script_hash,
        "split": result.get("split"),
        "bundle_manifest": bundle_manifest,
        "status": result.get("status"),
        "created_at": result.get("created_at"),
        "artifacts": result.get("artifacts", []),
        "stdout_lines": len((result.get("stdout") or "").splitlines()),
        "stderr_lines": len((result.get("stderr") or "").splitlines()),
    }
    (output_dir / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )


def run_analysis(
    script_path: Path,
    split: str,
    output_dir: Path,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run an analysis script inside a train-only data sandbox.

    Enforcements:
    1. Script must live under research/analysis/
    2. Split must not be validation or test
    3. Script must pass the static forbidden-pattern scan
    4. Script is executed with QRLAB_DATA_BUNDLE pointing to a
       materialized train-only parquet (isolated per-run temp dir)
    5. Script receives QRLAB_OUTPUT_DIR for writing outputs

    Args:
        script_path: Absolute path to the .py script
        split: Data split name ('train' is the only authorized value)
        output_dir: Where outputs and run_manifest.json will be written
        extra_env: Optional additional environment variables

    Returns:
        Result dict with status, artifacts, stdout, stderr, and enforcement details
    """
    result: dict[str, Any] = {
        "status": "error",
        "script": str(script_path),
        "split": split,
        "output_dir": str(output_dir),
        "created_at": _now(),
    }

    # --- 1. Split authorization ---
    if split in RESTRICTED_SPLITS:
        result["error"] = (
            f"Split '{split}' requires explicit authorization for analysis. "
            "Only 'train' is allowed by default."
        )
        result["error_type"] = "split_not_authorized"
        return result

    # --- 2. Script location enforcement ---
    allowed_analysis_dir = ROOT / "research" / "analysis"
    try:
        script_path.relative_to(allowed_analysis_dir)
    except ValueError:
        result["error"] = (
            f"Script must be under research/analysis/. Got: {script_path}\n"
            "Move your script to research/analysis/ before running."
        )
        result["error_type"] = "script_outside_allowed_dir"
        return result

    if not script_path.exists():
        result["error"] = f"Script not found: {script_path}"
        result["error_type"] = "script_not_found"
        return result

    # --- 3. Static scan ---
    violations = static_scan(script_path)
    result["static_scan"] = {"passed": not violations, "violations": violations}

    if violations:
        result["error"] = (
            f"Script failed static scan with {len(violations)} forbidden pattern(s). "
            "Use 'from qrlab_data import load_prices' instead of reading data files directly. "
            "See protocols/DATA_ACCESS_PROTOCOL.md."
        )
        result["error_type"] = "static_scan_violation"
        return result

    # --- 4. Load split config ---
    splits_cfg_path = ROOT / "configs/locked/splits.yaml"
    if not splits_cfg_path.exists():
        result["error"] = f"splits.yaml not found: {splits_cfg_path}"
        result["error_type"] = "config_missing"
        return result

    splits_cfg = _load_yaml(splits_cfg_path)
    split_cfg = splits_cfg.get(split)
    if not split_cfg:
        result["error"] = f"Unknown split '{split}' in splits.yaml"
        result["error_type"] = "unknown_split"
        return result

    prices_src = ROOT / "data" / "processed" / "prices.parquet"
    if not prices_src.exists():
        result["error"] = f"Source dataset not found: {prices_src}"
        result["error_type"] = "data_missing"
        return result

    script_hash = _hash_file(script_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    # --- 5. Materialize bundle and run ---
    with tempfile.TemporaryDirectory(prefix="qrlab_bundle_") as tmp:
        bundle_dir = Path(tmp) / "bundle"
        bundle_manifest = _materialize_bundle(split_cfg, prices_src, bundle_dir, split)

        env = {**os.environ}
        env["QRLAB_DATA_BUNDLE"] = str(bundle_dir)
        env["QRLAB_OUTPUT_DIR"] = str(output_dir)
        # Include both ROOT (for engine.*, tools.*) and ROOT/engine (so analysis
        # scripts can do `from qrlab_data import ...` without the package prefix)
        extra_paths = [str(ROOT), str(ROOT / "engine")]
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = ":".join(extra_paths + ([existing] if existing else []))
        if extra_env:
            env.update(extra_env)

        proc = subprocess.run(
            [sys.executable, str(script_path)],
            env=env,
            capture_output=True,
            text=True,
            cwd=str(ROOT),
        )

    result["returncode"] = proc.returncode
    result["stdout"] = proc.stdout
    result["stderr"] = proc.stderr

    if proc.returncode != 0:
        result["error"] = f"Script exited with return code {proc.returncode}."
        result["error_type"] = "script_runtime_error"
        _write_run_manifest(output_dir, result, script_hash, bundle_manifest)
        return result

    # --- 6. Collect artifacts ---
    artifacts = sorted(
        str(p.relative_to(output_dir))
        for p in output_dir.rglob("*")
        if p.is_file() and p.name != "run_manifest.json"
    )
    result["artifacts"] = artifacts
    result["status"] = "success"
    _write_run_manifest(output_dir, result, script_hash, bundle_manifest)

    return result
