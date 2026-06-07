# agent_work/

This directory is the agent's scratch space. It is **not** source of truth.

## Subdirectories

| Directory | Purpose |
|---|---|
| `inputs/` | Temporary input files the agent prepares before running a tool |
| `outputs/` | Temporary outputs from tool runs before they are processed |
| `drafts/` | Work-in-progress notes, scratch analyses, draft memos before they are moved to `research/` |

## Rules

- Agent has write access here without restriction.
- Do **not** store long-term results here. Final results go to `experiments/` (auto-created by the runner) and `research/` (memos, hypotheses).
- `outputs/` and `drafts/` are gitignored. `inputs/` contents are also not tracked unless added explicitly.
- Do not put `configs/locked/` data or `baseline_hashes.json` here.
