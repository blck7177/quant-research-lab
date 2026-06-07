# Research Memo Template

**Copy this template** to `research/memo_<YYYYMMDD>_<topic>.md` before starting a new research cycle.

---

# Research Memo — [Topic]

**Date:** YYYY-MM-DD
**Hypothesis target:** [brief description of the research question]

---

## 1. Source Scan

Summarize sources consulted. At least 3 required.

### Source 1

- Title / URL:
- Core claim:
- Maps to strategy idea:
- Applicable to our dataset (11 ETFs, 2000–2015, daily)? Limitations:

### Source 2

- Title / URL:
- Core claim:
- Maps to strategy idea:
- Applicable to our dataset? Limitations:

### Source 3

- Title / URL:
- Core claim:
- Maps to strategy idea:
- Applicable to our dataset? Limitations:

---

## 2. Candidate Strategy Families

### Candidate A — [Name]

```text
Signal definition: (concrete formula, not just a concept name)
Required data fields: (columns, frequency)
Portfolio construction rule: (how signal → weights)
Expected economic edge: (why this anomaly may persist)
Expected failure modes: (when/why it breaks)
Leakage risk: (any look-ahead?)
Implementation complexity: simple / moderate / complex
```

### Candidate B — [Name]

```text
Signal definition:
Required data fields:
Portfolio construction rule:
Expected economic edge:
Expected failure modes:
Leakage risk:
Implementation complexity:
```

### Candidate C — [Name]

```text
Signal definition:
Required data fields:
Portfolio construction rule:
Expected economic edge:
Expected failure modes:
Leakage risk:
Implementation complexity:
```

---

## 3. Strategy Selection

**Selected:** [Candidate X]

**Why selected:**

**Why NOT Candidate A:**

**Why NOT Candidate B:**

(fill in for all non-selected candidates)

**Expected edge:**

**Expected failure modes:**

**Simpler baseline exists?** (yes/no; if yes, what is it and why not use it first?)

---

## 4. Optimization Objective Check

Reference: `protocols/OPTIMIZATION_OBJECTIVES.md`

**Primary objective target:** Sharpe > [baseline] subject to MaxDD within 5pp of [baseline MaxDD]

**Secondary objectives to track:** CAGR, turnover, subperiod stability

---

## 5. Notes

Any additional observations, edge cases, or concerns.
