# Quant Research Lab — Agent Instructions

This repository is the source of truth for the quant research lab project.

## Before starting any task

1. Invoke the `quant-research-apprentice` skill.
2. Read `protocols/RESEARCH_PROTOCOL.md` first, then the remaining protocol files listed in the skill.
3. Check experiment status before opening a new experiment.

## Boundaries

- Use **only** commands exposed in `wrappers/`. Do not execute files under `engine/` or `tools/` directly.
- Do **not** modify `configs/locked/`, `engine/`, `tools/`, or `protocols/` unless explicitly instructed by the human maintainer.
- Do **not** modify protocols and implementation in the same run without explaining the rationale.
- Validators and wrappers are authoritative. Prompt instructions are guidance, not enforcement.
- Write agent drafts, scratch notes, and temporary outputs to `agent_work/`. Do not write outside the project root.

## Writable directories

```text
strategies/          strategy code (agent writes here)
research/            research memos, hypotheses, analysis scripts
agent_work/          drafts, scratch inputs/outputs
experiments/         auto-created by backtest runner
```

## Read-only directories (convention in Phase 1A)

```text
engine/
tools/
protocols/
configs/locked/
wrappers/
```

## Full rules

See `protocols/` and `.openclaw/skills/quant-research-apprentice/SKILL.md`.
