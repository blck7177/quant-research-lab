"""
Tests that the integrity engine correctly detects tampered protected files.
"""
from __future__ import annotations

import json
import sys
import tempfile
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from engine.integrity import check_integrity, compute_hashes, write_baseline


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


def test_baseline_exists() -> None:
    baseline = PROJECT_ROOT / "configs" / "locked" / "baseline_hashes.json"
    check("baseline_hashes.json exists", baseline.exists())
    if baseline.exists():
        data = json.loads(baseline.read_text())
        check("baseline_hashes.json is non-empty", bool(data), "file is empty")


def test_integrity_passes_on_clean_tree() -> None:
    ok, result = check_integrity(PROJECT_ROOT)
    check(
        "integrity check passes on clean tree",
        ok,
        json.dumps(result.get("changed", {}), indent=2) if not ok else "",
    )


def test_integrity_detects_tamper() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)

        # Copy a minimal protected structure
        (tmp_root / "protocols").mkdir()
        fake_proto = tmp_root / "protocols" / "FAKE_PROTOCOL.md"
        fake_proto.write_text("original content")

        (tmp_root / "engine").mkdir()
        fake_engine = tmp_root / "engine" / "fake_module.py"
        fake_engine.write_text("x = 1")

        (tmp_root / "tools").mkdir()
        (tmp_root / "configs" / "locked").mkdir(parents=True)

        # Write baseline
        write_baseline(tmp_root, out_path="configs/locked/baseline_hashes.json")

        # Tamper with a file
        fake_proto.write_text("TAMPERED content")

        # Check detects it
        ok, result = check_integrity(tmp_root, "configs/locked/baseline_hashes.json")
        check(
            "integrity detects file tampering",
            not ok and result.get("reason") == "hash_mismatch",
            f"got ok={ok}, reason={result.get('reason')}",
        )
        check(
            "tampered file is named in changed dict",
            "protocols/FAKE_PROTOCOL.md" in result.get("changed", {}),
            str(result.get("changed", {})),
        )


def test_integrity_detects_missing_baseline() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        ok, result = check_integrity(tmp_root, "configs/locked/baseline_hashes.json")
        check(
            "integrity fails when baseline is missing",
            not ok and result.get("reason") == "baseline_missing",
            f"got ok={ok}, reason={result.get('reason')}",
        )


def test_protected_paths_present() -> None:
    required = [
        "protocols",
        "engine",
        "tools",
        "configs/locked/splits.yaml",
        "configs/locked/metrics.yaml",
        "configs/locked/costs.yaml",
        "configs/locked/universe_policy.yaml",
    ]
    for rel in required:
        p = PROJECT_ROOT / rel
        check(f"protected path exists: {rel}", p.exists())


if __name__ == "__main__":
    print("=== test_integrity.py ===")
    print(f"PROJECT_ROOT={PROJECT_ROOT}")
    print()

    test_baseline_exists()
    print()
    test_integrity_passes_on_clean_tree()
    print()
    test_integrity_detects_tamper()
    print()
    test_integrity_detects_missing_baseline()
    print()
    test_protected_paths_present()

    print()
    print(f"Results: {PASS} passed, {FAIL} failed")
    sys.exit(0 if FAIL == 0 else 1)
