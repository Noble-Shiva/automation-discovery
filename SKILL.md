---
name: automation-discovery
description: Scan this OpenClaw workspace (memory, projects, heartbeats) and propose personalized automations. Groups are emergent (discovered from workspace themes) and automations are only enabled with explicit user permission.
---

# automation-discovery

Scan the current workspace and propose **personalized automation groups** that *emerge from the user’s actual work*.

This skill is intentionally conservative:
- **Detect, don’t assume** (recommend based on what’s actually present)
- **User control** (always ask before enabling anything)
- **Idempotent** (re-running should recognize what’s already configured)

## Workflow

### 1) Scan (read-only)
Produce JSON findings + themes:

```bash
python3 skills/automation-discovery/scripts/scan-workspace.py \
  --workspace /home/virus/.openclaw/workspace --pretty
```

Scanner output includes:
- memory inventory + lightweight keyword hits
- project folder inventory
- HEARTBEAT.md presence + detected checks
- `themes[]` (recurring keywords/items buckets)

### 2) Cluster themes into emergent groups
Convert scan output into 3–6 natural groups:

```bash
python3 skills/automation-discovery/scripts/scan-workspace.py --workspace /home/virus/.openclaw/workspace \
  | python3 skills/automation-discovery/scripts/cluster-themes.py --stdin --pretty
```

Notes:
- **System & Maintenance** is the only universal group (always present).

### 3) Generate recommendations (by group)
Use `references/detection-rules.md` to map groups/signals → suggested automations.

Presentation rules:
- Use **□** for not enabled; **✓** for already active.
- Keep it short by default (progressive disclosure). Add rationale only if asked.

Example format (dynamic groups):

```
🔍 Competitor Intelligence
  □ Competitor Watch: MyClaw, Team9, Antfarm [Enable?]

📦 Product Development
  □ open-claw-ai: Spec review reminder [Enable?]
  □ mission-control: Template status check [Enable?]

📊 Trading & Markets
  □ Market hours alert [Enable?]

🔋 System & Maintenance
  ✓ Battery Monitor — Already active
  □ Daily Briefing [Enable?]
  □ Memory Curator [Enable?]
```

### 4) Ask permission
Before enabling anything, ask explicit confirmation **per automation**:
- “Enable Daily Briefing at 09:00 every day? (yes/no)”
- “Enable Competitor Watch 2x/week? (yes/no)”

### 5) Configure automations
Use templates in `references/automation-templates.md`.

**Cron-based automations**
- Use the `cron` tool with `action="add"`.
- Ensure idempotence (stable `id` / unique name) and do not duplicate.

**Heartbeat-based automations**
- Update `/home/virus/.openclaw/workspace/HEARTBEAT.md`.
- Add checks under `## automation-discovery`.
- If a check already exists, do not add it again.

## Files
- Scanner: `scripts/scan-workspace.py`
- Theme clusterer: `scripts/cluster-themes.py`
- Detection rules: `references/detection-rules.md`
- Setup templates: `references/automation-templates.md`
