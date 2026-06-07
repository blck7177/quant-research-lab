# Quant Research Lab

A bounded research workspace for testing whether OpenClaw can act as an autonomous quant research apprentice.

The agent is not given example strategies. It must independently complete:

```text
research → hypothesis → data collection → strategy code → train backtest → debug → report
```

Phase 1A constraints:

* train split only — no test/validation data
* long-only target weights, no leverage, no shorting
* no broker / live trading access
* runner-level integrity checks
* automatic experiment logging

Conventionally read-only in Phase 1A (hard isolation deferred to Phase 1B Docker):

```text
protocols/   tools/   engine/   configs/locked/
```

---

## Setup for new users

### 1. Clone and install Python dependencies

```bash
git clone https://github.com/YOUR_USERNAME/quant-research-lab.git
cd quant-research-lab
pip install -e ".[dev]"
```

### 2. Patch local paths and prepare OpenClaw config

Run the setup script once after cloning. It replaces the `YOUR_PROJECT_ROOT`
placeholder in `SKILL.md` with your actual clone path, and prints the
exec-approvals snippet you need to merge into `~/.openclaw/exec-approvals.json`.

```bash
bash scripts/setup.sh
```

### 3. Configure `~/.openclaw/openclaw.json`

Merge the following into `~/.openclaw/openclaw.json`
(see `openclaw_integration/openclaw-config-snippet.json5` for reference):

```json
{
  "tools": {
    "exec": {
      "mode": "allowlist",
      "strictInlineEval": true
    }
  }
}
```

### 4. Merge exec-approvals into `~/.openclaw/exec-approvals.json`

The `setup.sh` output (step 2) prints a ready-to-merge JSON snippet.
Add the `allowlist` entries into the `agents.main.allowlist` array in your
`~/.openclaw/exec-approvals.json`.

### 5. Verify

```bash
bash scripts/check_openclaw_integration.sh
```

All checks should pass before running the agent.

---

## Directory layout

```text
.openclaw/skills/quant-research-apprentice/   ← agent skill (auto-loaded by OpenClaw)
protocols/          ← research rules, data policy, contracts
engine/             ← backtest engine (read-only)
strategies/         ← agent-written strategy code
tools/              ← CLI adapters called by wrappers
wrappers/           ← exec-allowlisted entry points for the agent
configs/locked/     ← immutable split/metric/cost config
data/               ← market data (re-downloadable, gitignored)
experiments/        ← experiment index + run directories
research/           ← memos, hypotheses, paper notes
agent_work/         ← agent scratch space
openclaw_integration/ ← runtime config templates
scripts/            ← setup and check utilities
```

---

## Running the agent

Start OpenClaw from the project root so the skill is auto-loaded:

```bash
cd quant-research-lab
openclaw
```

Then invoke the skill: *"Use the quant-research-apprentice skill to start a new research cycle."*
