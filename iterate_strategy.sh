#!/usr/bin/env bash
# iterate_strategy.sh — 对 cross_asset_trend_rotation 进行 N 轮 iterative improvement
# 用法: ./iterate_strategy.sh [总轮数] [session_id]
# 例：  ./iterate_strategy.sh 5
#       ./iterate_strategy.sh 5 c68afb0c-4c8d-416e-9ad7-22c8701cd457

set -euo pipefail

TOTAL="${1:-5}"
SESSION_ID="${2:-}"
LAB_ROOT="/home/ubuntu/quant-research-lab"
TIMEOUT=360   # 每轮最多等 360 秒

# ── 自动获取 session ID ─────────────────────────────────────────────────────
if [ -z "$SESSION_ID" ]; then
    SESSION_ID=$(openclaw sessions list 2>/dev/null \
        | grep "agent:main:main" \
        | grep -oP 'id:\K[a-f0-9-]+' \
        | head -1)
    if [ -z "$SESSION_ID" ]; then
        echo "[ERROR] 找不到 agent:main:main session，请先启动 OpenClaw。"
        exit 1
    fi
fi

echo "Session ID : $SESSION_ID"
echo "总轮数     : $TOTAL"
echo "Lab root   : $LAB_ROOT"
echo "每轮超时   : ${TIMEOUT}s"
echo ""

# ── 辅助函数：获取最新 experiment 指标 ─────────────────────────────────────
latest_metrics() {
    local exp_id
    exp_id=$(tail -1 "$LAB_ROOT/experiments/index.jsonl" \
        | python3 -c "import sys,json; print(json.loads(sys.stdin.read())['experiment_id'])" 2>/dev/null || echo "")
    if [ -n "$exp_id" ] && [ -f "$LAB_ROOT/experiments/$exp_id/metrics.json" ]; then
        echo "  Experiment : $exp_id"
        python3 -c "
import json
m = json.load(open('$LAB_ROOT/experiments/$exp_id/metrics.json'))
cagr    = m.get('cagr')
sharpe  = m.get('sharpe')
mdd     = m.get('max_drawdown')
vol     = m.get('volatility')
print(f'  CAGR       : {cagr:.2%}' if cagr is not None else '  CAGR       : N/A')
print(f'  Sharpe     : {sharpe:.3f}' if sharpe is not None else '  Sharpe     : N/A')
print(f'  Max DD     : {mdd:.2%}' if mdd is not None else '  Max DD     : N/A')
print(f'  Volatility : {vol:.2%}' if vol is not None else '  Volatility : N/A')
"
    elif [ -f "$LAB_ROOT/experiments/$exp_id/error.json" ]; then
        echo "  Experiment : $exp_id  [ERROR]"
        python3 -c "
import json
e = json.load(open('$LAB_ROOT/experiments/$exp_id/error.json'))
print('  Error type :', e.get('error_type','?'))
print('  Message    :', str(e.get('message','?'))[:120])
"
    fi
}

# ── 主循环 ──────────────────────────────────────────────────────────────────
BEFORE_COUNT=$(wc -l < "$LAB_ROOT/experiments/index.jsonl")

for i in $(seq 1 "$TOTAL"); do
    echo "════════════════════════════════════════════"
    echo " Iteration $i / $TOTAL  —  $(date -u '+%Y-%m-%d %H:%M UTC')"
    echo "════════════════════════════════════════════"

    ITER_NUM=$(printf '%02d' "$i")

    MSG="Iteration ${i} of ${TOTAL} — iterative strategy improvement.

Steps:
1. Use the file reading tool to read experiments/index.jsonl. Identify the latest successful experiment.
2. Use the file reading tool to read that experiment's metrics.json and report.md.
3. Propose EXACTLY ONE specific change to improve the strategy. Choose from:
   - Adjust one lookback window (momentum, MA, volatility period)
   - Change one scoring coefficient
   - Add or remove one filter (e.g. minimum weight threshold, max concentration cap)
   - Change rebalance frequency
4. State clearly: what you are changing, current value → new value, and why.
5. Edit strategies/cross_asset_trend_rotation.py with only that one change.
6. Validate: /home/ubuntu/quant-research-lab/wrappers/qrlab_validate_strategy --strategy strategies/cross_asset_trend_rotation.py
7. Run backtest: /home/ubuntu/quant-research-lab/wrappers/qrlab_run_backtest --strategy strategies/cross_asset_trend_rotation.py --dataset data/processed/prices.parquet --split train --experiment-name iter_${ITER_NUM}_<3_word_description>
8. Append one line to research/hypotheses.md summarising: iteration number, change made, result (Sharpe / CAGR / MaxDD).

Rules:
- Use the file reading tool for ALL file reads. Do NOT use exec for reading files.
- Only approved wrapper commands for exec.
- Train split only. No validation/test data.
- If backtest errors, debug and fix before recording result."

    echo "[→] Sending iteration $i message to agent..."
    echo ""

    if openclaw agent --session-id "$SESSION_ID" -m "$MSG" --timeout "$TIMEOUT"; then
        echo ""
        echo "[✓] Iteration $i agent turn completed."
    else
        echo ""
        echo "[!] openclaw agent returned non-zero for iteration $i (timeout or error)."
    fi

    echo ""
    echo "── Latest result ──"
    latest_metrics
    echo ""

    # 每轮之间停 3 秒，给 gateway 喘息
    if [ "$i" -lt "$TOTAL" ]; then
        echo "Pausing 3s before next iteration..."
        sleep 3
    fi
done

# ── 完成汇总 ────────────────────────────────────────────────────────────────
AFTER_COUNT=$(wc -l < "$LAB_ROOT/experiments/index.jsonl")
NEW_COUNT=$((AFTER_COUNT - BEFORE_COUNT))

echo ""
echo "════════════════════════════════════════════"
echo " 全部 ${TOTAL} 轮完成！新增 ${NEW_COUNT} 个 experiments。"
echo " 运行分析脚本查看完整结果："
echo "   python3 /home/ubuntu/quant-research-lab/analyze_experiments.py"
echo "════════════════════════════════════════════"
