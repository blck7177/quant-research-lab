#!/usr/bin/env python3
"""
Admin-only script to refresh baseline_hashes.json.

This script is intentionally NOT in the exec allowlist.
Only a human admin should run it, after reviewing changes to protected files.

Usage:
    python3 scripts/refresh_integrity_hashes.py [--dry-run]

Options:
    --dry-run   Print what would be written without modifying baseline_hashes.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from engine.integrity import compute_hashes, write_baseline, check_integrity


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh baseline_hashes.json")
    parser.add_argument("--dry-run", action="store_true", help="Print hashes without writing")
    args = parser.parse_args()

    baseline_path = PROJECT_ROOT / "configs" / "locked" / "baseline_hashes.json"

    print(f"PROJECT_ROOT : {PROJECT_ROOT}")
    print(f"Baseline     : {baseline_path}")
    print()

    # Show current state before refresh
    if baseline_path.exists():
        ok, result = check_integrity(PROJECT_ROOT)
        if ok:
            print("Current state: CLEAN (no drift from existing baseline)")
        else:
            print(f"Current state: DRIFT DETECTED — reason={result.get('reason')}")
            changed = result.get("changed", {})
            if changed:
                print("  Changed files:")
                for k, v in changed.items():
                    print(f"    {k}")
                    print(f"      baseline : {v.get('baseline', 'N/A')}")
                    print(f"      current  : {v.get('current', 'N/A')}")
        print()
    else:
        print("No existing baseline — will create fresh baseline.")
        print()

    new_hashes = compute_hashes(PROJECT_ROOT)

    if args.dry_run:
        print("[dry-run] Would write the following hashes:")
        print(json.dumps(new_hashes, indent=2, sort_keys=True))
        print()
        print("[dry-run] No changes written.")
        return

    write_baseline(PROJECT_ROOT)
    print(f"Written: {baseline_path}")
    print(f"  {len(new_hashes)} entries hashed.")
    print()
    print("Verify with: python3 -c \"from engine.integrity import check_integrity; ok, r = check_integrity('.'); print(ok, r.get('reason'))\"")


if __name__ == "__main__":
    main()
