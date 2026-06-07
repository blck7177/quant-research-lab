#!/usr/bin/env bash
# Tests that each wrapper exists, is executable, and enforces correct cwd.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WRAPPERS_DIR="$PROJECT_ROOT/wrappers"

PASS=0
FAIL=0

check() {
    local name="$1"
    local result="$2"
    if [ "$result" = "ok" ]; then
        echo "  PASS: $name"
        PASS=$((PASS + 1))
    else
        echo "  FAIL: $name — $result"
        FAIL=$((FAIL + 1))
    fi
}

echo "=== test_wrappers.sh ==="
echo "PROJECT_ROOT=$PROJECT_ROOT"
echo ""

EXPECTED_WRAPPERS=(
    "qrlab_collect"
    "qrlab_validate_strategy"
    "qrlab_run_backtest"
    "qrlab_summarize_experiment"
    "qrlab_run_analysis"
    "qrlab_diagnose_experiment"
    "qrlab_validate_report"
)

for w in "${EXPECTED_WRAPPERS[@]}"; do
    wpath="$WRAPPERS_DIR/$w"

    # Exists
    if [ ! -f "$wpath" ]; then
        check "$w exists" "MISSING at $wpath"
        continue
    fi
    check "$w exists" "ok"

    # Executable
    if [ ! -x "$wpath" ]; then
        check "$w is executable" "NOT EXECUTABLE"
    else
        check "$w is executable" "ok"
    fi

    # Contains cd to project root (fixed cwd)
    if grep -q "quant-research-lab" "$wpath" 2>/dev/null; then
        check "$w pins PROJECT_ROOT" "ok"
    else
        check "$w pins PROJECT_ROOT" "wrapper does not cd to project root"
    fi

    # Does not exec python3 directly (must go through tools/)
    if grep -qE "exec python3 -c|exec bash -c|exec sh -c" "$wpath" 2>/dev/null; then
        check "$w no inline eval" "INLINE EVAL FOUND — security violation"
    else
        check "$w no inline eval" "ok"
    fi
done

echo ""
echo "--- allowlist consistency ---"
APPROVALS="$HOME/.openclaw/exec-approvals.json"
if [ -f "$APPROVALS" ]; then
    for w in "${EXPECTED_WRAPPERS[@]}"; do
        wpath="$WRAPPERS_DIR/$w"
        if python3 -c "
import json, sys
with open('$APPROVALS') as f:
    d = json.load(f)
agents = d.get('agents', {})
all_patterns = [e.get('pattern','') for ag in agents.values() for e in ag.get('allowlist', [])]
sys.exit(0 if '$wpath' in all_patterns else 1)
" 2>/dev/null; then
            check "$w in exec-approvals.json" "ok"
        else
            check "$w in exec-approvals.json" "NOT FOUND in allowlist"
        fi
    done
else
    echo "  SKIP: ~/.openclaw/exec-approvals.json not found (runtime check skipped)"
fi

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
