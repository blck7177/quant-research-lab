# Experiment Protocol

## Experiment Folder Structure

Every backtest invocation creates an experiment folder under `experiments/`.

Required experiment files:

```text
request.json
hypothesis.md
strategy_snapshot.py
data_manifest.json
config_snapshot.json
engine_hash.json
metrics.json or error.json
weights.csv
equity_curve.csv
report.md
```

The runner maintains:

```text
experiments/index.jsonl
```

---

## Experiment Status Model

Every experiment has a status value. These are the valid statuses and their meanings:

| Status | Meaning |
|--------|---------|
| `unvalidated` | Backtest ran and produced metrics, but `qrlab_validate_report` has not been run yet |
| `incomplete` | `qrlab_validate_report` was run and found issues (placeholders, missing sections, missing diagnostics) |
| `success` | `qrlab_validate_report` returned `status = success` — experiment is complete |
| `failed` | Backtest produced an `error.json` (strategy crash, integrity error, etc.) |
| `rejected` | `report.md` does not exist — experiment cannot be validated |
| `created` | Experiment directory was created but backtest never ran |

**An experiment is NOT complete until `qrlab_validate_report` returns `status = success`.**

Check experiment status at any time:

```bash
# Status of a single experiment
/home/ubuntu/quant-research-lab/wrappers/qrlab_summarize_experiment --exp-id <exp_id>

# All incomplete/unvalidated experiments
/home/ubuntu/quant-research-lab/wrappers/qrlab_summarize_experiment --status incomplete --recent 5

# Rebuild full summary dashboard
/home/ubuntu/quant-research-lab/wrappers/qrlab_summarize_experiment --all
```

---

## Incomplete Gating Rule

Before starting a new experiment, check for pending incomplete experiments.

If any recent experiments have `status = incomplete` or `status = unvalidated`:

1. **Preferred action**: Repair the experiment — fill in the report and run `qrlab_validate_report`.
2. **Acceptable action**: Explicitly abandon — write a one-sentence abandonment reason in the experiment's `report.md` under `## Next Iteration`, then run `qrlab_validate_report` to gate it as `incomplete` (acknowledged).
3. **Justified exception**: Starting a clearly different research direction — document the reason in the new experiment's report.

Do not silently accumulate incomplete experiments. Each incomplete experiment represents an unresolved research debt.

---

## General Rules

- Every backtest must have a hypothesis.
- Failed experiments must be logged and never deleted.
- Do not iterate on validation in Phase R1/R2.
- Do not use validation/test data in Phase R1/R2.
- Maximum suggested backtests per research cycle: 5 (default).
- For an explicit iterative improvement run, the limit may be extended to 20 per session.

---

## Iteration Taxonomy

Every iteration must be classified as exactly one of the following types. Record the type in the report.

| Type | Description |
|------|-------------|
| `signal_change` | Changing the signal generation logic (new indicator, different formula, different signal family) |
| `universe_change` | Changing which assets are included or how the universe is filtered |
| `weighting_change` | Changing how signals are converted to portfolio weights (e.g. equal-weight → vol-inverse-weight) |
| `risk_control_change` | Adding or modifying a drawdown control, volatility scaling, position cap, or stop rule |
| `rebalance_change` | Changing rebalance frequency or trigger condition |
| `regime_filter_change` | Adding or changing a macro regime filter or market condition gate |
| `parameter_change` | Changing a numerical parameter of an otherwise unchanged signal/logic (lookback window, threshold, coefficient) |

### Consecutive Parameter Change Limit

`parameter_change` iterations may not exceed **2 consecutive rounds** without a structural iteration in between.

If the last 2 consecutive iterations were both `parameter_change`, the next iteration must be a different type.

### Structural Change Definition

A structural change is any iteration type other than `parameter_change`.

A structural change must **materially alter** at least one of:
- signal generation logic
- portfolio construction method
- risk control mechanism
- rebalance logic
- universe selection

**Cosmetic changes do not qualify** as structural. Examples of disqualifying cosmetic changes:
- Renaming a variable
- Reordering lines of code
- Adding a comment
- Extracting a function without changing its logic
- Changing a parameter and calling it a "new signal"

---

## Required Per-Iteration Documentation

Before running each backtest (other than the first in a new research cycle), record in the experiment name or report:

```text
Iteration type: <one of the taxonomy types above>
What changed: <specific description, e.g. "momentum lookback 126 → 63">
Current value → New value: <if parameter_change>
Why this change may improve the objective: <economic or statistical rationale>
What failure mode does this address: <which weakness of the previous version>
Which metric should improve if the hypothesis is right: <Sharpe / MaxDD / CAGR / etc.>
```

Rationale must be written **before** running the backtest, not invented after seeing results.

---

## Optimization Objective Gate

After each backtest result is available, consult:

```text
/home/ubuntu/quant-research-lab/protocols/OPTIMIZATION_OBJECTIVES.md
```

Do not declare an iteration "better" based on Sharpe alone. Apply the multi-objective rule defined there.
