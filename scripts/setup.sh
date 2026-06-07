#!/usr/bin/env bash
# One-time setup after cloning the repo.
# Patches YOUR_PROJECT_ROOT placeholder in SKILL.md and prints the
# exec-approvals snippet you need to merge into ~/.openclaw/exec-approvals.json.
#
# Usage: bash scripts/setup.sh
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== quant-research-lab setup ==="
echo "PROJECT_ROOT=$PROJECT_ROOT"
echo ""

# ── 1. Patch SKILL.md ────────────────────────────────────────────────────────
SKILL="$PROJECT_ROOT/.openclaw/skills/quant-research-apprentice/SKILL.md"

if grep -q "YOUR_PROJECT_ROOT" "$SKILL"; then
    sed -i "s|YOUR_PROJECT_ROOT|$PROJECT_ROOT|g" "$SKILL"
    echo "[1/3] Patched SKILL.md — replaced YOUR_PROJECT_ROOT with $PROJECT_ROOT"
else
    echo "[1/3] SKILL.md already patched (no YOUR_PROJECT_ROOT placeholder found)"
fi

# ── 2. Ensure wrappers are executable ────────────────────────────────────────
chmod +x "$PROJECT_ROOT"/wrappers/qrlab_*
echo "[2/3] Set execute permission on all wrappers"

# ── 3. Print exec-approvals snippet ──────────────────────────────────────────
echo ""
echo "[3/3] Merge the following entries into ~/.openclaw/exec-approvals.json"
echo "      Add them inside agents.main.allowlist (or create the file if needed)."
echo ""
echo "---"
python3 - "$PROJECT_ROOT" <<'PYEOF'
import sys, json

project_root = sys.argv[1]
wrappers = [
    "qrlab_collect",
    "qrlab_validate_strategy",
    "qrlab_run_backtest",
    "qrlab_summarize_experiment",
    "qrlab_run_analysis",
    "qrlab_diagnose_experiment",
    "qrlab_validate_report",
]
entries = [
    {
        "id": w.replace("_", "-"),
        "pattern": f"{project_root}/wrappers/{w}",
        "source": "manual",
    }
    for w in wrappers
]
print(json.dumps({"allowlist_entries_to_merge": entries}, indent=2))
PYEOF
echo "---"

echo ""
echo "Done. Next steps:"
echo "  1. Merge the allowlist entries above into ~/.openclaw/exec-approvals.json"
echo "  2. Merge openclaw_integration/openclaw-config-snippet.json5 into ~/.openclaw/openclaw.json"
echo "  3. Run: bash scripts/check_openclaw_integration.sh"
