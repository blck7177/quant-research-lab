# REPORT COMPLETENESS PROTOCOL

## Purpose

An experiment is not considered `success` until its report passes the completeness gate.
This protocol defines what "complete" means and how the gate is enforced.

---

## Status Model

Experiments now have four possible statuses:

| Status | Meaning |
|---|---|
| `success` | Backtest ran AND report passed validation |
| `incomplete` | Backtest ran but report has unfilled sections or missing diagnostics |
| `failed` | Backtest failed to run (code error, data error, integrity error) |
| `rejected` | report.md is missing — experiment cannot be evaluated |

The runner (`qrlab_run_backtest`) sets an initial status of `success` in the
report template, reflecting only that the backtest ran. The actual research
completeness is determined by `qrlab_validate_report`.

---

## Required Sections

The following sections must be present in `report.md` and contain substantive
content (>= 5 words, no placeholder text):

| Section | What to write |
|---|---|
| `## Hypothesis` | The specific, falsifiable claim being tested |
| `## Data Used` | Dataset name, split, date range, tickers |
| `## Results` | Key metrics: Sharpe, CAGR, MaxDD, hit rate |
| `## Baseline Comparison` | Strategy vs SPY (from `diagnostics/benchmark_comparison.json`) |
| `## Diagnostics Summary` | Subperiod stability, worst drawdown, turnover notes |
| `## Failure Modes` | Conditions under which the strategy is expected to fail |
| `## Next Iteration` | Concrete next step: refine, reject, or promote |

---

## Forbidden Placeholder Text

The following strings are banned in all required sections:

```
TBD  TODO  FIXME  placeholder  PLACEHOLDER
```

If any of these appear, the section is considered unfilled regardless of word count.

---

## Diagnostics Gate

The validator also checks that Level 0 diagnostics are present and complete:

```
diagnostics/
  subperiod_sharpe.json     → must exist and module status = "ok"
  drawdown_table.json       → must exist and module status = "ok"
  benchmark_comparison.json → must exist and module status = "ok"
  turnover_stats.json       → must exist and module status = "ok"
```

If diagnostics are missing, run `qrlab_diagnose_experiment` first.

---

## Workflow

```
1. qrlab_run_backtest → sets initial status = success in report.md, auto-generates diagnostics
2. agent reads diagnostics/*, fills in report.md sections
3. qrlab_validate_report → updates ## Status to success or incomplete
4. If incomplete: agent addresses the listed issues, re-runs validator
```

`qrlab_validate_report` is an **independent wrapper** — it does not run
as part of the backtest. The agent must call it explicitly after filling the report.

---

## Usage

```bash
# Validate and apply (updates report.md)
qrlab_validate_report --experiment-id exp_20260606T024131Z

# Dry run (check only, no changes written)
qrlab_validate_report --experiment-id exp_20260606T024131Z --dry-run
```

The command writes `experiments/<id>/validation_result.json` with the full
issue list and per-section results.

---

## Acceptance Criteria (R3.3)

- `exp_20260606T024131Z` (all-TBD report) → `incomplete` with a full issue list
- A filled report with all sections → `success`
- A report missing `## Diagnostics Summary` → `incomplete`
- A report missing `## Baseline Comparison` → `incomplete`
- `report.md` absent → `rejected`
