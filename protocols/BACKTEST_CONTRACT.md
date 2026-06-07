# Backtest Contract

Backtests must be run only through:

```bash
/home/ubuntu/quant-research-lab/wrappers/qrlab_run_backtest
```

Phase 1A allows only:

```text
--split train
```

Runner responsibilities:

1. Load locked config.
2. Check protected file integrity.
3. Load train-only data.
4. Import strategy.
5. Build context.
6. Call `generate_weights(context)`.
7. Validate weights.
8. Apply transaction costs.
9. Compute metrics.
10. Save experiment snapshot.
11. Return JSON.

The runner must always return JSON.

Success JSON must include:

```text
status
experiment_id
strategy_file
split
period
metrics
artifacts
```

Error JSON must include:

```text
status
experiment_id
error_type
failed_check
message
debug_hint
```
