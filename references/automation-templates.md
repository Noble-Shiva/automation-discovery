# automation templates

These are **copy/paste templates** for automations that `automation-discovery` may recommend.

Principles:
- Prefer **stable identifiers** so repeat installs are idempotent.
- Prefer **read-only** operations unless explicitly requested.
- Always ask for user confirmation before enabling.

---

## 1) Daily Briefing (cron)

**Purpose:** Send a short summary of priorities at a fixed time (e.g., 09:00 daily).

**Inputs:**
- Today + yesterday `memory/YYYY-MM-DD.md`
- `HEARTBEAT.md` (current checklist)
- Open tasks in `projects/` (optional)

**Cron spec (example):**
- At 09:00 every day

**Cron tool payload (template):**

```json
{
  "action": "add",
  "id": "automation-discovery.daily-briefing",
  "schedule": "0 9 * * *",
  "timezone": "Asia/Calcutta",
  "prompt": "Create a Daily Briefing. Read today+yesterday memory/*.md, HEARTBEAT.md, and summarize priorities + upcoming events. Keep it <= 10 bullets. Ask clarifying questions only if blocking.",
  "channel": "telegram"
}
```

---

## 2) Memory Curator (weekly cron)

**Purpose:** Weekly cleanup: distill recent daily memory notes into `MEMORY.md` and keep daily notes tidy.

**Cron spec (example):**
- Every Sunday at 18:00

**Cron tool payload (template):**

```json
{
  "action": "add",
  "id": "automation-discovery.memory-curator",
  "schedule": "0 18 * * 0",
  "timezone": "Asia/Calcutta",
  "prompt": "Weekly Memory Curator: review the last 7 memory/YYYY-MM-DD.md files and propose edits to MEMORY.md. Do NOT overwrite without showing a diff. If nothing important, say so.",
  "channel": "telegram"
}
```

---

## 3) Battery Monitor (heartbeat)

**Purpose:** Lightweight periodic check during heartbeats to warn if battery is low.

**HEARTBEAT.md section (template):**

```md
## automation-discovery
- [ ] Battery Monitor: if battery < 25% and not charging, notify me.
```

**Implementation note:** The agent should use available OS/battery tooling when present (e.g., `upower -i ...`) and only notify on threshold crossings.

---

## 4) Project Pulse (heartbeat)

**Purpose:** Periodic project health check (git status, stale branches, failing tests, TODO hotspots).

**HEARTBEAT.md section (template):**

```md
## automation-discovery
- [ ] Project Pulse: check projects/ for dirty git repos, failing tests, or long-stale branches; summarize only changes since last check.
```

**Implementation note:** Maintain a small state file (e.g., `memory/project-pulse-state.json`) so the heartbeat stays quiet unless something changed.

---

## 5) Competitor Watch (cron)

**Purpose:** Recurring web scan on named competitors/products mentioned in memory notes.

**Cron spec (example):**
- Twice per week (Mon/Thu at 10:30)

**Cron tool payload (template):**

```json
{
  "action": "add",
  "id": "automation-discovery.competitor-watch",
  "schedule": "30 10 * * 1,4",
  "timezone": "Asia/Calcutta",
  "prompt": "Competitor Watch: identify competitors from memory notes (or use the saved watchlist), search web for notable changes/releases/pricing in last 7 days. Summarize in 8 bullets max with sources.",
  "channel": "telegram"
}
```

**Optional watchlist file:**
- `research/competitors.md` (one competitor per line) if the user wants explicit control.
