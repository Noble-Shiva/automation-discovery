# detection rules (emergent groups)

This document maps **workspace findings** (from `scan-workspace.py`) into **emergent groups** (via `cluster-themes.py`) and then into **automation recommendations**.

Principles:
- Groups should **emerge from the user’s workspace**, not from a fixed 3-tier taxonomy.
- **System & Maintenance** is the only universal group (always present).
- Keep output manageable: **3–6 groups**.
- Recommend only what is supported by observed signals.
- Ask permission before enabling anything.

---

## Inputs

### 1) Scanner output (`scan-workspace.py`)
Key fields:
- `memory.files[]` and `memory.keyword_hits.*`
- `projects.projects[]` and `projects.other_top_level_folders[]`
- `heartbeat.checks[]` and `signals.detected_existing.*`
- `themes[]` (recurring keywords/items buckets)

### 2) Theme clustering output (`cluster-themes.py`)
Key fields:
- `groups[]`: ordered, human-facing group objects (3–6 typically)
- group `items`: concrete things found (project names, competitor names, etc.)
- group `evidence`: why it matched

---

## Theme detection rules (scanner)

`scan-workspace.py` should:
1. Extract **recurring keywords** from:
   - `memory/*.md`
   - `HEARTBEAT.md` (if present)
   - project/folder names (strong signal)
2. Avoid junk terms:
   - strip URLs and code blocks
   - ignore stopwords and short tokens
3. Populate `themes[]` with:
   - `id` (stable)
   - `label` (coarse category label)
   - `keywords` (top terms)
   - `items` (concrete entities: competitor names, project names)
   - `score` (simple frequency-derived score)

Notes:
- Scanner output is **signals**, not recommendations.
- Keep evidence lightweight; do not include private excerpts.

---

## Group naming rules (clusterer)

`cluster-themes.py` should:
- Match categories by simple keyword patterns (no ML).
- Use human, natural names (examples):
  - “Competitor Intelligence”
  - “Trading & Markets”
  - “Content Pipeline”
  - “Social Media”
  - “Health & Fitness”
  - “Product Development”
- Prefer **concrete items** in the group (e.g., project names, competitor names).
- Always include:
  - `System & Maintenance`

---

## Recommendation rules (per group)

Recommendations should be generated *within the detected groups*.

### Universal: 🔋 System & Maintenance
Always include these candidates (mark ✓ if already active):
- **Battery Monitor** (heartbeat check)
  - ✓ if `signals.detected_existing.battery_monitor == true`
- **Daily Briefing** (cron)
  - ✓ if detected existing in `HEARTBEAT.md` OR cron id exists: `automation-discovery.daily-briefing`
  - default schedule: daily 09:00
- **Memory Curator** (cron)
  - recommend if `signals.has_memory == true`
  - ✓ if detected existing OR cron id exists: `automation-discovery.memory-curator`
  - default schedule: weekly Sun 18:00

### 🔍 Competitor Intelligence
Recommend **Competitor Watch** if:
- `signals.competitor_mentions > 0` OR `signals.competitor_names` non-empty

Title:
- `Competitor Watch: <name1>, <name2>` (limit 3; “+N more”)

✓ Already active if:
- `signals.detected_existing.competitor_watch == true`
- OR known cron id exists: `automation-discovery.competitor-watch`

Default schedule:
- 2x/week (Mon/Thu)

### 📦 Product Development / Projects
Recommend **Project Pulse** if:
- `signals.project_count >= 1`

Mechanism:
- Heartbeat check that summarizes only deltas (git status/last commit age/etc. should be opt-in)

✓ Already active if:
- `signals.detected_existing.project_pulse == true`

Per-project ideas (only if relevant signals exist):
- “<project>: Spec review reminder”
- “<project>: Weekly dependency update check”

### ✍️ Content Pipeline
Recommend based on detected content keywords (draft/publish/newsletter/etc.):
- Draft reminder
- Publish scheduler
- Editorial calendar ping

### 📱 Social Media
Recommend based on detected social keywords:
- Engagement tracker
- Post scheduler reminders

### 📊 Trading & Markets
Recommend based on detected trading keywords:
- Market hours alert
- Portfolio check-in reminder

### 💪 Health & Fitness
Recommend based on detected health keywords:
- Workout streak nudges
- Sleep logging reminder

---

## Idempotence rules

1. Never add duplicate `HEARTBEAT.md` bullets.
2. Prefer a dedicated section `## automation-discovery` in `HEARTBEAT.md`.
3. When enabling cron jobs, use stable IDs:
   - `automation-discovery.daily-briefing`
   - `automation-discovery.memory-curator`
   - `automation-discovery.competitor-watch`
4. If a cron ID already exists, do not add again; offer to update schedule/prompt instead.

---

## Safety / privacy rules

- Do not include raw personal memory excerpts in recommendations unless the user asks.
- Competitor Watch should cite sources and avoid scraping paywalled/private data.
- Avoid running project commands that could modify state (`npm install`, migrations) unless the user explicitly approves.
