"""
analyze_experiments.py — 汇总并比较所有 iter_* experiments 的指标
用法: python3 analyze_experiments.py [--all]
      --all  包含 dry-run / smoke-test，默认只显示 iter_* 和 cross_asset_*
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


LAB_ROOT = Path(__file__).parent


def load_experiments(include_all: bool = False) -> list[dict]:
    index_path = LAB_ROOT / "experiments" / "index.jsonl"
    if not index_path.exists():
        return []

    rows = []
    for line in index_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        entry = json.loads(line)
        exp_id = entry.get("experiment_id", "")
        name = entry.get("experiment_name", "")

        if not include_all:
            # 只看 iter_* 和正式策略实验，跳过 smoke-test / error-test / dry-run
            if any(skip in name for skip in ("smoke", "error_test", "dry_run", "integrity")):
                continue

        exp_dir = LAB_ROOT / "experiments" / exp_id
        metrics_path = exp_dir / "metrics.json"
        error_path = exp_dir / "error.json"
        strategy_snap = exp_dir / "strategy_snapshot.py"

        row = {
            "experiment_id": exp_id,
            "experiment_name": name,
            "split": entry.get("split", "?"),
            "strategy": entry.get("strategy", "?"),
            "status": "unknown",
            "cagr": None,
            "sharpe": None,
            "max_drawdown": None,
            "volatility": None,
            "turnover": None,
            "hit_rate": None,
            "error_type": None,
            "strategy_lines": None,
        }

        if metrics_path.exists():
            m = json.loads(metrics_path.read_text(encoding="utf-8"))
            row.update({
                "status": "success",
                "cagr": m.get("cagr"),
                "sharpe": m.get("sharpe"),
                "max_drawdown": m.get("max_drawdown"),
                "volatility": m.get("volatility"),
                "turnover": m.get("turnover"),
                "hit_rate": m.get("hit_rate"),
            })
        elif error_path.exists():
            e = json.loads(error_path.read_text(encoding="utf-8"))
            row["status"] = "error"
            row["error_type"] = e.get("error_type", "?")

        if strategy_snap.exists():
            row["strategy_lines"] = len(strategy_snap.read_text(encoding="utf-8").splitlines())

        rows.append(row)

    return rows


def fmt(v, fmt_str: str, fallback: str = "  N/A  ") -> str:
    if v is None:
        return fallback
    return format(v, fmt_str)


def print_table(rows: list[dict]) -> None:
    if not rows:
        print("没有找到符合条件的 experiments。")
        return

    header = (
        f"{'#':>3}  "
        f"{'Experiment Name':<42}  "
        f"{'Status':<8}  "
        f"{'CAGR':>7}  "
        f"{'Sharpe':>7}  "
        f"{'MaxDD':>8}  "
        f"{'Vol':>7}  "
        f"{'Turnover':>8}  "
        f"{'Lines':>6}"
    )
    sep = "─" * len(header)
    print(sep)
    print(header)
    print(sep)

    best_sharpe_idx = None
    best_sharpe_val = float("-inf")

    for i, r in enumerate(rows):
        sharpe = r["sharpe"]
        if r["status"] == "success" and sharpe is not None and sharpe > best_sharpe_val:
            best_sharpe_val = sharpe
            best_sharpe_idx = i

    for i, r in enumerate(rows):
        marker = " ★" if i == best_sharpe_idx else "  "
        name = r["experiment_name"][:42]
        print(
            f"{i+1:>3}{marker}"
            f"{name:<42}  "
            f"{r['status']:<8}  "
            f"{fmt(r['cagr'], '.2%'):>7}  "
            f"{fmt(r['sharpe'], '.3f'):>7}  "
            f"{fmt(r['max_drawdown'], '.2%'):>8}  "
            f"{fmt(r['volatility'], '.2%'):>7}  "
            f"{fmt(r['turnover'], '.4f'):>8}  "
            f"{str(r['strategy_lines'] or 'N/A'):>6}"
        )

    print(sep)


def _objective_verdict(
    r: dict,
    baseline_sharpe: float,
    baseline_mdd: float,
    baseline_turnover: float | None,
) -> tuple[str, list[str]]:
    """
    Apply multi-objective selection rule from OPTIMIZATION_OBJECTIVES.md.
    Returns (verdict, reasons) where verdict is one of: PREFERRED / ACCEPTABLE / REJECT / N/A
    """
    if r["status"] != "success" or r["sharpe"] is None:
        return "N/A", ["no metrics"]

    sharpe = r["sharpe"]
    mdd = r["max_drawdown"]
    turnover = r["turnover"]

    reasons = []
    reject = False
    acceptable = False

    sharpe_delta = sharpe - baseline_sharpe
    mdd_delta = (mdd - baseline_mdd) if (mdd is not None and baseline_mdd is not None) else None

    # Primary: Sharpe
    if sharpe_delta > 0.01:
        reasons.append(f"Sharpe +{sharpe_delta:.3f} ↑")
    elif sharpe_delta >= -0.01:
        reasons.append(f"Sharpe ~{sharpe_delta:+.3f} (flat)")
    else:
        reasons.append(f"Sharpe {sharpe_delta:.3f} ↓")

    # MaxDD constraint: reject if worse by > 5pp without meaningful Sharpe gain
    if mdd_delta is not None:
        if mdd_delta < -0.05 and sharpe_delta <= 0.05:
            reasons.append(f"MaxDD {mdd_delta:+.1%} (violates -5pp constraint)")
            reject = True
        elif mdd_delta < -0.05:
            reasons.append(f"MaxDD {mdd_delta:+.1%} (accepted: Sharpe gain > 0.05)")
            acceptable = True
        elif mdd_delta > 0.05:
            reasons.append(f"MaxDD {mdd_delta:+.1%} ↑ (drawdown improved)")
        else:
            reasons.append(f"MaxDD {mdd_delta:+.1%} (within tolerance)")

    # Turnover check
    if turnover is not None and baseline_turnover is not None and baseline_turnover > 0:
        turnover_ratio = turnover / baseline_turnover
        if turnover_ratio > 2.0 and sharpe_delta <= 0:
            reasons.append(f"Turnover {turnover_ratio:.1f}x baseline (reject: no Sharpe gain)")
            reject = True
        elif turnover_ratio > 1.5:
            reasons.append(f"Turnover {turnover_ratio:.1f}x baseline (elevated)")
        else:
            reasons.append(f"Turnover {turnover_ratio:.1f}x baseline (OK)")

    if reject:
        return "REJECT", reasons
    if acceptable:
        return "ACCEPTABLE", reasons
    if sharpe_delta > 0 and (mdd_delta is None or mdd_delta >= -0.05):
        return "PREFERRED", reasons
    if sharpe_delta >= -0.01:
        return "FLAT", reasons
    return "REJECT", reasons


def print_improvement_summary(rows: list[dict]) -> None:
    """比较每一轮相对上一轮成功实验的 Sharpe 变化。"""
    success = [r for r in rows if r["status"] == "success" and r["sharpe"] is not None]
    if len(success) < 2:
        print("成功实验数量不足，无法比较改进。")
        return

    print("\n── Sharpe 改进轨迹 ──")
    prev_sharpe = success[0]["sharpe"]
    print(f"  基准 ({success[0]['experiment_name'][:35]}): Sharpe = {prev_sharpe:.4f}")

    for r in success[1:]:
        delta = r["sharpe"] - prev_sharpe
        arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "→")
        print(
            f"  {arrow} {r['experiment_name'][:35]:<35}  "
            f"Sharpe = {r['sharpe']:.4f}  ({delta:+.4f})"
        )
        prev_sharpe = r["sharpe"]

    best = max(success, key=lambda x: x["sharpe"])
    worst = min(success, key=lambda x: x["sharpe"])
    print(f"\n  最佳 Sharpe : {best['sharpe']:.4f}  ({best['experiment_name']})")
    print(f"  最差 Sharpe : {worst['sharpe']:.4f}  ({worst['experiment_name']})")
    total_delta = success[-1]["sharpe"] - success[0]["sharpe"]
    print(f"  总改进      : {total_delta:+.4f}  ({success[0]['experiment_name']} → {success[-1]['experiment_name']})")


def print_objective_summary(rows: list[dict]) -> None:
    """Multi-objective evaluation per OPTIMIZATION_OBJECTIVES.md."""
    success = [r for r in rows if r["status"] == "success" and r["sharpe"] is not None]
    if len(success) < 2:
        return

    baseline = success[0]
    b_sharpe = baseline["sharpe"]
    b_mdd = baseline["max_drawdown"]
    b_turnover = baseline["turnover"]

    print("\n── Objective-Based Evaluation (vs baseline) ──")
    print(f"  Baseline: {baseline['experiment_name'][:45]}")
    print(f"    Sharpe={b_sharpe:.4f}  MaxDD={fmt(b_mdd, '.2%')}  Turnover={fmt(b_turnover, '.4f')}")
    print()

    best_candidate = None
    best_sharpe = b_sharpe

    for r in success[1:]:
        verdict, reasons = _objective_verdict(r, b_sharpe, b_mdd, b_turnover)
        verdict_icon = {"PREFERRED": "✓", "ACCEPTABLE": "~", "FLAT": "→", "REJECT": "✗", "N/A": "?"}.get(verdict, "?")
        print(
            f"  [{verdict_icon}] {verdict:<10}  {r['experiment_name'][:40]:<40}"
            f"  Sharpe={fmt(r['sharpe'], '.4f')}  MaxDD={fmt(r['max_drawdown'], '.2%')}"
        )
        for reason in reasons:
            print(f"              {reason}")
        print()

        if verdict == "PREFERRED" and r["sharpe"] > best_sharpe:
            best_sharpe = r["sharpe"]
            best_candidate = r

    if best_candidate:
        print(f"  ★ Best risk-adjusted candidate: {best_candidate['experiment_name']}")
        print(f"    Sharpe={best_candidate['sharpe']:.4f}  MaxDD={fmt(best_candidate['max_drawdown'], '.2%')}  "
              f"Turnover={fmt(best_candidate['turnover'], '.4f')}")
    else:
        print("  No iteration cleared the multi-objective threshold vs baseline.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="包含 smoke-test 等辅助实验")
    args = parser.parse_args()

    rows = load_experiments(include_all=args.all)

    print(f"\n{'═'*80}")
    print(f"  Quant Research Lab — Experiment Analysis")
    print(f"  共找到 {len(rows)} 个实验（use --all 查看全部）")
    print(f"{'═'*80}\n")

    print_table(rows)
    print_improvement_summary(rows)
    print_objective_summary(rows)
    print()


if __name__ == "__main__":
    main()
