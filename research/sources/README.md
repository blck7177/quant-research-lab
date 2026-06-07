# Research Sources

This directory contains summaries of external research sources that the agent may use for source-grounded research memos.

Each file should follow the naming convention:

```text
<author_year>_<short_title>.md
```

Examples:
- `jegadeesh_titman_1993_momentum.md`
- `asness_moskowitz_pedersen_2013_value_momentum.md`
- `harvey_liu_zhu_2016_factor_zoo.md`

## File Format

Each source file should contain:

```markdown
# [Title]

**Authors:** ...
**Year:** ...
**Source:** journal / SSRN / book / URL
**Link:** ...

## Core Claim

What does this paper find?

## Testable Strategy Idea

How does the finding translate into a strategy rule?

## Data Requirements

What data, frequency, and market is needed?

## Limitations

What are the known limitations, especially for our dataset (11 ETFs, 2000–2015, daily)?

## Leakage Risk

Any look-ahead concerns in the original paper?
```
