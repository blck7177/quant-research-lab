#!/usr/bin/env bash
# Deployment sanity check — verifies project integration files are in place.
# Run from the project root: bash scripts/check_openclaw_integration.sh
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PASS=0
FAIL=0

check_file() {
    local path="$1"
    local label="${2:-$1}"
    if [ -f "$path" ]; then
        echo "  OK  : $label"
        PASS=$((PASS + 1))
    else
        echo "  MISS: $label"
        FAIL=$((FAIL + 1))
    fi
}

check_exec() {
    local path="$1"
    local label="${2:-$1}"
    if [ -x "$path" ]; then
        echo "  OK  : $label (executable)"
        PASS=$((PASS + 1))
    else
        echo "  MISS: $label (not executable or missing)"
        FAIL=$((FAIL + 1))
    fi
}

echo "=== check_openclaw_integration.sh ==="
echo "PROJECT_ROOT=$PROJECT_ROOT"
echo ""

echo "--- Project structure ---"
check_file "$PROJECT_ROOT/AGENTS.md"
check_file "$PROJECT_ROOT/README.md"
check_file "$PROJECT_ROOT/.openclaw/skills/quant-research-apprentice/SKILL.md" "project skill"
check_file "$PROJECT_ROOT/openclaw_integration/exec-approvals.template.json"
check_file "$PROJECT_ROOT/openclaw_integration/openclaw-config-snippet.json5"

echo ""
echo "--- Protocol files ---"
for proto in RESEARCH_PROTOCOL DATA_POLICY BACKTEST_CONTRACT STRATEGY_CONTRACT \
             EXPERIMENT_PROTOCOL REPORT_PROTOCOL PERMISSION_POLICY OPTIMIZATION_OBJECTIVES; do
    check_file "$PROJECT_ROOT/protocols/${proto}.md"
done

echo ""
echo "--- Wrappers ---"
for w in qrlab_collect qrlab_validate_strategy qrlab_run_backtest \
          qrlab_summarize_experiment qrlab_run_analysis qrlab_diagnose_experiment \
          qrlab_validate_report; do
    check_exec "$PROJECT_ROOT/wrappers/$w"
done

echo ""
echo "--- Locked configs ---"
for cfg in splits.yaml metrics.yaml costs.yaml universe_policy.yaml baseline_hashes.json; do
    check_file "$PROJECT_ROOT/configs/locked/$cfg"
done

echo ""
echo "--- Tests ---"
check_file "$PROJECT_ROOT/tests/test_wrappers.sh"
check_file "$PROJECT_ROOT/tests/test_integrity.py"
check_file "$PROJECT_ROOT/tests/test_contracts.py"

echo ""
echo "--- Runtime checks ---"

# Check exec-approvals.json exists at runtime path
APPROVALS="$HOME/.openclaw/exec-approvals.json"
if [ -f "$APPROVALS" ]; then
    echo "  OK  : ~/.openclaw/exec-approvals.json exists"
    PASS=$((PASS + 1))

    # Check all wrappers are in allowlist
    for w in qrlab_collect qrlab_validate_strategy qrlab_run_backtest \
              qrlab_summarize_experiment qrlab_run_analysis qrlab_diagnose_experiment \
              qrlab_validate_report; do
        wpath="$PROJECT_ROOT/wrappers/$w"
        if python3 -c "
import json, sys
d = json.load(open('$APPROVALS'))
patterns = [e.get('pattern','') for ag in d.get('agents',{}).values() for e in ag.get('allowlist',[])]
sys.exit(0 if '$wpath' in patterns else 1)
" 2>/dev/null; then
            echo "  OK  : $w in exec-approvals.json"
            PASS=$((PASS + 1))
        else
            echo "  WARN: $w NOT in exec-approvals.json allowlist"
            FAIL=$((FAIL + 1))
        fi
    done
else
    echo "  SKIP: ~/.openclaw/exec-approvals.json not found — deploy from template:"
    echo "        openclaw_integration/exec-approvals.template.json"
fi

# Check if skill is visible to OpenClaw (optional, requires openclaw CLI)
if command -v openclaw &>/dev/null; then
    cd "$PROJECT_ROOT"
    if openclaw skills list 2>/dev/null | grep -q "quant-research-apprentice"; then
        echo "  OK  : skill 'quant-research-apprentice' visible to OpenClaw"
        PASS=$((PASS + 1))
    else
        echo "  WARN: skill 'quant-research-apprentice' NOT in 'openclaw skills list'"
        echo "        Ensure OpenClaw is run from project root: $PROJECT_ROOT"
        FAIL=$((FAIL + 1))
    fi
else
    echo "  SKIP: openclaw CLI not found — skill visibility check skipped"
fi

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] && echo "Integration check PASSED." && exit 0 || echo "Integration check FAILED." && exit 1
