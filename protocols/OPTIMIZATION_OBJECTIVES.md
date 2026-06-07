# Optimization Objectives

## Primary Objective

Maximize train-split Sharpe ratio **subject to** the following constraint:

```text
Max Drawdown must not be materially worse than the current best experiment.

"Materially worse" is defined as: MaxDD degrades by more than 5 percentage points
(e.g. from -43% to worse than -48%).
```

An iteration that improves Sharpe but violates the MaxDD constraint is **not considered an improvement** unless there is explicit justification for accepting the drawdown increase.

---

## Secondary Objectives

After confirming the primary objective is met, also assess:

| Objective | Direction | Notes |
|-----------|-----------|-------|
| CAGR | Higher is better | Absolute return quality |
| Max Drawdown | Less negative is better | Penalty for severe loss periods |
| Drawdown duration | Shorter is better | Recovery speed matters |
| Average turnover | Lower is better | High turnover increases cost drag |
| Subperiod stability | More stable is better | Sharpe should not be driven by one sub-period |
| Parameter sensitivity | Lower is better | Results should not hinge on exact parameter values |
| Complexity | Lower is better | Prefer simpler strategy if performance is equal |

---

## Multi-Objective Selection Rule

When comparing two experiments (e.g. new iteration vs previous best), apply this decision logic:

### Preferred if all of the following hold:

1. Sharpe is higher (or equal)
2. MaxDD is not materially worse (within 5pp)
3. Turnover is not substantially higher (within 50% relative increase)
4. The improvement is not driven by a single sub-period (check 2000–2007 vs 2008–2015)

### Acceptable with written justification if:

- Sharpe is lower but MaxDD is substantially better (> 5pp improvement)
- Sharpe is marginally lower but CAGR and stability are better

### Reject if:

- MaxDD worsens by more than 5pp without Sharpe improving meaningfully (> 0.05)
- Turnover more than doubles with no Sharpe improvement
- Improvement disappears when parameters are perturbed ±20%

---

## Subperiod Stability Check

For each successful experiment, if possible, check:

```text
2000-01-01 to 2007-12-31:  Sharpe = ?
2008-01-01 to 2015-12-31:  Sharpe = ?
```

A strategy that earns all its Sharpe in 2008 (the financial crisis) may be curve-fitted to tail events.

Record subperiod results in the experiment report.

---

## Current Baseline Reference

The current best experiment on record is:

```text
iter_01_shorter_lookback
Sharpe: 0.504
CAGR: 7.25%
MaxDD: -46.87%
Turnover: ~2.9%
```

Any new experiment must be evaluated against this baseline using the rules above.

Update this section when a new best experiment is established.

---

## What Not to Optimize

Do not optimize for:

- Sharpe alone without checking MaxDD
- In-sample perfect fit (memorizing the train period)
- Parameter settings that only work in a narrow range
- Strategies that require data not available in the approved universe
