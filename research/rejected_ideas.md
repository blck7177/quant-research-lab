# Rejected Ideas

## 2026-06-05
- Idea: Use an unsupported validation split in Phase 1A.
- Reason rejected: Protocol only allows train split.
- Evidence: qrlab_validate_strategy rejected `--split train` argument because the validator does not accept a split flag; backtest runner enforces split via its own `--split train` requirement.
- Whether it can be revisited later: No, not for Phase 1A.
