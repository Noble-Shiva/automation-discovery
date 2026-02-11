# Automation Discovery

**Scan your workspace. Discover what to automate. Enable with permission.**

> Your AI doesn't just run automations — it discovers what YOU need automated.

---

## What It Does

This skill scans your OpenClaw workspace `!./openclaw/workspace` and **discovers personalized automation opportunities** based on your actual content — not generic templates.

**The magic:** Groups are **emergent**, not hardcoded. Different users get different recommendations based on their workspace.

---

## Quick Start

```bash
# Scan your workspace and see recommendations
python3 scripts/scan-workspace.py | python3 scripts/cluster-themes.py --stdin --table
```

---

## Example Output

For a workspace with trading notes, competitors research, and projects:

```
{
  "schema_version": "1.0",
  "workspace": "/home/user/.openclaw/workspace",
  "groups": [
    {
      "id": "trading_markets",
      "name": "Trading & Markets",
      "items": [],
      "evidence": { "score": 13, "matched_keywords": ["trade", "stocks", "options"] }
    },
    {
      "id": "competitors",
      "name": "Competitor Intelligence", 
      "items": ["SimpleClaw.com", "StartClaw.com"],
      "evidence": { "score": 6, "matched_keywords": ["competitor", "rival"] }
    },
    {
      "id": "research",
      "name": "Research", 
      "items": ["x.com/article-a7682", "x.com/article-a7682", "medium.com/7asqr"],
      "evidence": { "score": 6, "matched_keywords": ["research", "nuclear"] }
    },
    {
      "id": "system_maintenance",
      "name": "System & Maintenance",
      "items": [
        { "id": "battery_monitor", "status": "active" },
        { "id": "daily_briefing", "status": "suggested" }
      ]
    }
  ]
}

** Automation Discovery**

| Group | Items | Action |
|-------|-------|--------|
|  Trading & Markets | — | ☐ Enable? |
|  Competitor Intelligence | MyClaw.ai, Team9.ai | ☐ Enable? |
|  System & Maintenance |  Battery Monitor, ☐ Daily Briefing | — |

*3 groups detected*
```

For a **content creator's** workspace, they might see:

```
| Group | Items | Action |
|-------|-------|--------|
|  Content Pipeline | blog-posts, drafts | ☐ Enable? |
|  Social Media | twitter-scheduler | ☐ Enable? |
|  System & Maintenance | ☐ Daily Briefing | ☐ Enable? |
```

**Same skill, completely different results** — because groups emerge from YOUR data.

---

## How It Works

### 1. Scan (`scan-workspace.py`)

Reads your workspace:
- `memory/*.md` — extracts topics and keywords
- `projects/` — detects project names
- `HEARTBEAT.md` — finds existing automations
- Folder names — signals about your work

Outputs JSON with themes and signals.

Doesn't read confidential data like `tokens`, `passwords`, `auth-profiles`, `openclaw.json`

### 2. Cluster (`cluster-themes.py`)

Takes scan output and clusters into **3-6 emergent groups**:

| Category | Detected From |
|----------|---------------|
|  Trading & Markets | trade, stocks, options, portfolio |
|  Content Pipeline | blog, content, draft, publish |
|  Competitor Intelligence | competitor, rival, vs, watchlist |
|  Product Development | spec, roadmap, feature, PR |
|  Social Media | twitter, linkedin, engagement |
|  Health & Fitness | workout, gym, health, steps |
|  System & Maintenance | **Always included** |

Groups only appear if keywords are detected in YOUR workspace.

### 3. Present & Ask Permission

The skill presents recommendations and **asks before enabling anything**. No automations run without your explicit approval.

---

## Usage

### Basic (JSON output)
```bash
python3 scripts/scan-workspace.py --workspace /path/to/workspace | \
python3 scripts/cluster-themes.py --stdin --pretty
```

### With Table Summary
```bash
python3 scripts/scan-workspace.py | python3 scripts/cluster-themes.py --stdin --table
```

### Custom Workspace
```bash
python3 scripts/scan-workspace.py --workspace ~/my-workspace --pretty
```

---

## CLI Options

### scan-workspace.py

| Flag | Description |
|------|-------------|
| `--workspace` | Path to workspace (default: current dir) |
| `--pretty` | Pretty-print JSON output |

### cluster-themes.py

| Flag | Description |
|------|-------------|
| `--input` | Path to scan JSON file |
| `--stdin` | Read scan JSON from stdin |
| `--pretty` | Pretty-print JSON output |
| `--table` | Output JSON + table summary |
| `--max-groups` | Max groups to show (default: 6) |

---

## Automation Templates

Once you approve a group, these automations can be enabled:

| Automation | Type | What It Does |
|------------|------|--------------|
| **Daily Briefing** | Cron (9AM) | Summarize priorities for the day |
| **Memory Curator** | Cron (weekly) | Review daily logs → update MEMORY.md |
| **Battery Monitor** | Heartbeat | Alert when battery ≤ 10% |
| **Project Pulse** | Heartbeat | Check git status on active projects |
| **Competitor Watch** | Cron (2x/week) | Scan for competitor updates |

See `references/automation-templates.md` for full details.

---

## Design Principles

1. **Emergent, not hardcoded** — Groups come from your data
2. **Permission-based** — Nothing enables without approval
3. **Idempotent** — Re-running detects what's already set up
4. **Privacy-first** — No raw memory excerpts leaked
5. **Universal fallback** — System & Maintenance always appears

---

## File Structure

```
automation-discovery/
├── SKILL.md                 # Main skill instructions
├── README.md                # This file
├── scripts/
│   ├── scan-workspace.py    # Workspace scanner
│   └── cluster-themes.py    # Theme clustering
└── references/
    ├── automation-templates.md   # Cron/heartbeat templates
    └── detection-rules.md        # Clustering rules
```

---

## Installation

### From ClawHub 
```
clawhub install automation-discovery
```

### Manual
Copy the `automation-discovery/` folder to your workspace's `skills/` directory.

---

## Contributing

Ideas for new category patterns or automation templates? PRs welcome!

---

## License

MIT

---

*Built with 🐝 by Bumble Bee & Shikamaru*
