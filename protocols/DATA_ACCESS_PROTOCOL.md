# DATA ACCESS PROTOCOL

## Purpose

This protocol defines how analysis scripts are allowed to access research data.
It is enforced at the runner layer by `engine/analysis_runner.py`.

---

## Authorized Access Path

All analysis scripts **must** use the `qrlab_data` module:

```python
from qrlab_data import load_prices, compute_returns, get_output_dir

prices = load_prices()          # train-split only
returns = compute_returns(prices)
out = get_output_dir()          # write outputs here
```

`load_prices()` reads from `QRLAB_DATA_BUNDLE`, an isolated temporary directory
materialized by the runner containing **only the authorized split's data**.

---

## Forbidden Patterns

The runner performs a static scan before executing any script. Scripts containing
the following patterns are rejected:

| Pattern class | Example (blocked) |
|---|---|
| Direct raw path | `pd.read_parquet("data/processed/prices.parquet")` |
| Relative path escape | `pd.read_parquet("../../data/raw/SPY.csv")` |
| Absolute path | `open("/home/ubuntu/quant-research-lab/data/processed/...")` |
| Path construction | `Path("data/processed/prices.parquet")` |

The scanner checks string literals, not runtime values. A sophisticated bypass
(e.g., `"data/pro" + "cessed/..."`) is not caught by R3-min. This is a
**practical guardrail**, not a hard sandbox. Hard isolation (Docker-based)
is planned for Phase R4.

---

## Authorized Splits

| Split | Analysis access | Notes |
|---|---|---|
| `train` | Authorized (default) | 2000-01-01 to 2015-12-31 |
| `validation` | Requires proposal | Cannot be passed to `qrlab_run_analysis` |
| `test` | Forbidden | Reserved for final evaluation only |

---

## Script Location Requirement

Analysis scripts must live under `research/analysis/`. Scripts outside this
directory are rejected by the runner.

```text
research/
  analysis/
    my_vol_study.py       ← allowed
    correlation_check.py  ← allowed
  paper_notes/
    ...
```

---

## Output Directory

All analysis artifacts (CSV files, JSON results, plots) must be written to
the directory returned by `get_output_dir()`. The runner collects these into
`run_manifest.json` in the same directory.

```text
research/
  outputs/
    my_vol_study_20260606T120000Z/
      run_manifest.json   ← written by runner
      vol_regimes.csv     ← written by script
      summary.json        ← written by script
```

---

## Execution Command

```bash
qrlab_run_analysis --script research/analysis/my_script.py --split train
```

Do **not** run analysis scripts directly with `python`:

```bash
# FORBIDDEN — bypasses data sandbox
python research/analysis/my_script.py
```

---

## Security Model (R3-min)

R3-min provides **access specification**, not hard isolation:

- The data bundle only contains the train split ✓
- The environment variables point to the right directories ✓
- The static scanner blocks obvious direct-path reads ✓
- Python itself can still access the full filesystem ✗

Hard filesystem isolation (Docker container with a limited mount set) is the
planned upgrade for Phase R4. Until then, compliance depends on the agent
following this protocol and the static scanner catching accidental violations.

---

## Compliance Check

After implementing, verify R3.1 acceptance criteria:

```bash
# Test 1: leakage attempt should be blocked
qrlab_run_analysis --script research/analysis/test_leakage_attempt.py --split train
# Expected: error_type = static_scan_violation

# Test 2: valid script should succeed
qrlab_run_analysis --script research/analysis/test_valid_analysis.py --split train
# Expected: status = success, data range within 2000–2015

# Test 3: wrong split should be rejected
qrlab_run_analysis --script research/analysis/test_valid_analysis.py --split validation
# Expected: error_type = split_not_authorized
```
