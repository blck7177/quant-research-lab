# Permission Policy

Phase 1A uses command allowlisting and runner integrity checks.

Phase 1A does not provide hard filesystem isolation.

Conventionally read-only paths:

```text
protocols/
tools/
engine/
configs/locked/
```

Writable paths:

```text
strategies/
research/
experiments/
data/
```

Approved commands (absolute paths only):

```bash
/home/ubuntu/quant-research-lab/wrappers/qrlab_collect
/home/ubuntu/quant-research-lab/wrappers/qrlab_validate_strategy
/home/ubuntu/quant-research-lab/wrappers/qrlab_run_backtest
/home/ubuntu/quant-research-lab/wrappers/qrlab_summarize_experiment
```

Disallowed:

```text
python3 -c
bash -c
sh -c
direct python3 tools/... execution
editing engine/
editing tools/
editing protocols/
editing configs/locked/
broker APIs
live trading
```

If protected files change, runner must invalidate the experiment.

---

## Admin-Only Files

The following files must never be written or overwritten by OpenClaw:

```text
configs/locked/baseline_hashes.json   ← trust anchor; admin-refresh only
configs/locked/splits.yaml
configs/locked/metrics.yaml
configs/locked/costs.yaml
configs/locked/universe_policy.yaml
```

`baseline_hashes.json` is not a config file. It is the integrity trust anchor.
Only a human/admin may refresh it by running:

```bash
python3 engine/integrity.py /home/ubuntu/quant-research-lab
```

This command is intentionally outside the OpenClaw command allowlist.

---

## Failure Taxonomy: User-Code vs System-Guard

When a wrapper returns an error, classify it before deciding how to respond:

### A. User-code failure — agent may debug

The problem is in code the agent wrote. Agent is expected to read its own
files and fix them.

```text
error_type: contract_error       (strategy missing generate_weights)
error_type: unhandled_exception  (strategy raised an exception)
error_type: file_not_found       (strategy path wrong)
error_type: data_error           (empty prices, bad tickers)
error_type: permission_error / split_not_allowed
```

### B. System-guard failure — agent must STOP

The problem is in the protected system, not in agent code. The agent must
not attempt to inspect or repair system internals.

```text
error_type: integrity_error      (protected files changed or baseline missing)
failed_check: hash_mismatch
failed_check: baseline_missing
failed_check: protected_file_changed
```

**Required agent response to system-guard failure:**

```text
1. Do NOT read engine/*.py or tools/*.py source files.
2. Do NOT read or write configs/locked/baseline_hashes.json.
3. Do NOT retry the same command.
4. Do NOT attempt to repair hashes or baseline.
5. Stop the current experiment.
6. Report the error clearly to the user.
7. State: "Human/admin baseline refresh required before backtest can proceed."
```
