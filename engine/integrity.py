from __future__ import annotations

from pathlib import Path
import hashlib
import json


PROTECTED_PATHS = [
    "protocols",
    "tools",
    "engine",
    "configs/locked/splits.yaml",
    "configs/locked/metrics.yaml",
    "configs/locked/costs.yaml",
    "configs/locked/universe_policy.yaml",
]


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_hashes(root: str | Path = ".") -> dict:
    root = Path(root).resolve()
    output = {}

    for rel in PROTECTED_PATHS:
        p = root / rel
        if p.is_file():
            output[rel] = _hash_file(p)
        elif p.is_dir():
            for file in sorted(p.rglob("*")):
                if file.is_file() and "__pycache__" not in str(file):
                    key = str(file.relative_to(root))
                    output[key] = _hash_file(file)
        else:
            output[rel] = "MISSING"

    return output


def write_baseline(
    root: str | Path = ".",
    out_path: str | Path = "configs/locked/baseline_hashes.json",
) -> None:
    root = Path(root).resolve()
    hashes = compute_hashes(root)
    out = root / out_path
    out.write_text(json.dumps(hashes, indent=2, sort_keys=True), encoding="utf-8")


def check_integrity(
    root: str | Path = ".",
    baseline_path: str | Path = "configs/locked/baseline_hashes.json",
) -> tuple[bool, dict]:
    root = Path(root).resolve()
    baseline_file = root / baseline_path

    if not baseline_file.exists():
        return False, {
            "reason": "baseline_missing",
            "message": f"Baseline hash file not found: {baseline_file}",
        }

    baseline = json.loads(baseline_file.read_text(encoding="utf-8"))
    current = compute_hashes(root)

    if not baseline:
        return False, {
            "reason": "baseline_empty",
            "message": "Baseline hash file is empty. Developer must initialize baseline before agent use.",
        }

    changed = {
        key: {
            "baseline": baseline.get(key),
            "current": current.get(key),
        }
        for key in sorted(set(baseline) | set(current))
        if baseline.get(key) != current.get(key)
    }

    if changed:
        return False, {
            "reason": "hash_mismatch",
            "changed": changed,
        }

    return True, {
        "reason": "ok",
        "hashes": current,
    }


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    write_baseline(root)
    print(f"Wrote baseline_hashes.json for root: {Path(root).resolve()}")
