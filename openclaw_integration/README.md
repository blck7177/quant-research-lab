# OpenClaw Integration

This directory contains reference configuration for integrating this project with an OpenClaw runtime.

## Setup steps

### 1. Merge exec-approvals

Copy `exec-approvals.template.json` entries into `~/.openclaw/exec-approvals.json`.

**Do not replace the entire file.** Merge the allowlist entries manually, or use a diff/merge tool.
Each entry must use the absolute path matching your deployment (default: `/home/ubuntu/quant-research-lab/wrappers/`).

### 2. Patch openclaw.json

Merge the snippet in `openclaw-config-snippet.json5` into `~/.openclaw/openclaw.json`.

Minimum required:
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

### 3. Verify skill is discoverable

Run OpenClaw from the project root:
```bash
cd /home/ubuntu/quant-research-lab
openclaw skills list
```

Confirm `quant-research-apprentice` appears in the list.
If not, the skill at `.openclaw/skills/quant-research-apprentice/SKILL.md` may not be in the search path.

### 4. Run integration check

```bash
bash scripts/check_openclaw_integration.sh
```
