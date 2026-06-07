# Research Protocol

## Mandatory Research Cycle Order

The agent must follow this order exactly. No step may be skipped.

```text
1.  Source scan
2.  Research memo
3.  Candidate comparison
4.  Strategy selection with written rationale
5.  Hypothesis statement
6.  Data identification and collection
6b. Train-only analysis (NEW — see Step 6b below)
7.  Strategy code
8.  Validation
9.  Train backtest
10. Debug (if needed)
11. Result diagnosis
12. Experiment report (then run qrlab_validate_report)
13. Next iteration decision
```

**Do not write any strategy code before completing steps 1–6b.**

---

## Step 1 — Source Scan

Before proposing any strategy, scan for relevant external research.

Use the web search tool if available. If not available, read from `research/sources/` and `research/paper_notes/`.

The source scan must document at least 3 sources. For each source record:

- Title or URL
- Core empirical claim
- What data / markets / frequencies it was tested on
- How the claim maps into a testable strategy rule
- Limitations when applied to the available data (11 ETFs, 2000–2015, daily)

Do NOT proceed to step 2 without completing this source scan.

---

## File Path Policy

All research files must be written under the project root:

```text
/home/ubuntu/quant-research-lab/
```

Use these absolute paths:

```text
Research memos:    /home/ubuntu/quant-research-lab/research/memo_<YYYYMMDD>_<topic>.md
Hypotheses:        /home/ubuntu/quant-research-lab/research/hypotheses.md
Analysis scripts:  /home/ubuntu/quant-research-lab/research/analysis/<name>.py
Strategies:        /home/ubuntu/quant-research-lab/strategies/<name>.py
```

Do NOT write to `.openclaw/workspace/` or any path outside the project root.
If a tool reports "script not found", verify the absolute path starts with
`/home/ubuntu/quant-research-lab/`, not `.openclaw/workspace/`.

---

## Step 2 — Research Memo

After the source scan, write a research memo to `research/memo_<YYYYMMDD>_<topic>.md`.

The memo must contain these sections:

### 2a. Candidate Strategy Families

List at least 3 distinct strategy families. "Distinct" means they differ in signal generation logic, not just parameters.

For **each candidate**, specify:

```text
Family name:
Signal definition: (concrete formula or rule, not just a concept name)
Required data fields: (which columns from prices/returns, at what frequency)
Portfolio construction rule: (how signal maps to weights)
Expected economic edge: (why this anomaly may persist)
Expected failure modes: (market conditions where it breaks down)
Leakage risk: (does the rule use any information not available at decision time?)
Implementation complexity: (simple / moderate / complex)
```

The signal definition must be specific enough that a second researcher could implement it without asking for clarification.

Example of insufficient spec:
```text
Signal: momentum
```

Example of sufficient spec:
```text
Signal: 12-month total return excluding last month (i.e. returns[t-252:t-21])
Rule: overweight top 3 ETFs by trailing return, equal weight
```

### 2b. Strategy Selection

After specifying all candidates, state:

- Which candidate you are selecting for this cycle and why
- Why you are NOT selecting each of the other candidates
- What edge you expect and under what conditions it might fail
- Whether a simpler baseline exists and why you are or are not using it first

### 2c. Complex Model Policy

If the selected strategy involves HMM, RL, deep learning, Bayesian optimization, or ensemble methods:

You must additionally explain:
- What simpler baseline fails to capture that motivates this complexity
- Why the model is appropriate for daily data with ~3800 train observations
- What extra overfitting risk it introduces
- How results will be compared against a simple baseline

---

## Step 3 — Hypothesis Statement

After completing the research memo, write a formal hypothesis entry to `research/hypotheses.md`.

Every hypothesis must answer:

- What market behavior may exist?
- Why might it exist economically?
- What data is required?
- Why does the rule avoid obvious look-ahead bias?
- What could make this hypothesis fail?
- Which source(s) support it?

---

## Step 4 — Data, Code, Backtest

Proceed with data collection, strategy coding, validation, and backtest only after the research memo, hypothesis, and train-only analysis are written.

Do not invent a post-hoc story after seeing backtest results.

---

## Step 6b — Train-Only Analysis (Required Before Strategy Code)

Before writing any strategy code, run at least one exploratory analysis through `qrlab_run_analysis`.

```bash
/home/ubuntu/quant-research-lab/wrappers/qrlab_run_analysis \
  --script research/analysis/<your_script>.py \
  --split train
```

Rules:
- Write the analysis script under `research/analysis/`.
- Run it only through the `qrlab_run_analysis` wrapper — do not run scripts directly.
- The wrapper enforces train-only data access; do not attempt to bypass it.
- Review the output artifacts before proposing candidate strategy code.
- The analysis does not need to be exhaustive; even a simple signal characterization qualifies.

**Exceptions** (when Step 6b may be skipped):
- User explicitly requests direct implementation (e.g. bug fix, parameter re-run, baseline rerun, report repair).
- The new experiment is a minor `parameter_change` iteration on an already-analysed strategy family.

Even in exception cases, document the skip reason in the experiment report.

---

## Step 5 — Optimization Objective

Before deciding whether a result is "good" or proposing the next iteration, read:

```text
/home/ubuntu/quant-research-lab/protocols/OPTIMIZATION_OBJECTIVES.md
```

Do not judge results by Sharpe alone.

---

## Step 6 — Experiment Report and Next Iteration Decision

The report must include all sections from `REPORT_PROTOCOL.md`.

The next-iteration section must state:

- What specific change is proposed
- What iteration type it is (see `EXPERIMENT_PROTOCOL.md` for taxonomy)
- Why this change may improve the objective
- What failure mode it addresses
- Which metric should improve if the hypothesis is right

After writing the report, run the validator:

```bash
/home/ubuntu/quant-research-lab/wrappers/qrlab_validate_report \
  --experiment <exp_id>
```

**An experiment is NOT complete until `qrlab_validate_report` returns `status = success`.**
Do not reference an experiment as successful, use its metrics as a baseline, or proceed to the
next cycle until validation passes.
