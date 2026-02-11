#!/usr/bin/env python3
"""cluster-themes.py

Takes scan output from scan-workspace.py and clusters detected themes into
human-friendly groups (3-6 typically).

Design goals:
- No ML / no external calls
- Deterministic, explainable grouping
- "System & Maintenance" is the only universal group (always present)

Usage:
  python3 cluster-themes.py --input /path/to/scan.json --pretty
  python3 scan-workspace.py --workspace ... | python3 cluster-themes.py --stdin

Output:
  { schema_version, clustered_at, workspace, groups: [...] }

Each group:
  { id, name, emoji, items, evidence }

"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple


# Category patterns are applied to raw keywords, project names, and theme labels.
CATEGORY_PATTERNS: List[Tuple[str, str, str, List[str]]] = [
    ("trading_markets", "Trading & Markets", "📊", ["trade", "trading", "stock", "stocks", "options", "market", "markets", "portfolio", "crypto", "futures"]),
    ("content_writing", "Content Pipeline", "✍️", ["blog", "content", "post", "article", "writing", "draft", "publish", "newsletter", "seo"]),
    ("competitors", "Competitor Intelligence", "🔍", ["competitor", "competitors", "rival", "rivals", "alternative", "alternatives", "vs", "watchlist", "watch"]),
    ("health_fitness", "Health & Fitness", "💪", ["workout", "health", "fitness", "gym", "run", "running", "sleep", "steps"]),
    ("social", "Social Media", "📱", ["twitter", "x", "linkedin", "social", "engagement", "followers", "post schedule"]),
    ("product_dev", "Product Development", "📦", ["spec", "roadmap", "feature", "bugs", "issue", "jira", "pr", "pull request", "release"]),
]


SYSTEM_GROUP = {
    "id": "system_maintenance",
    "name": "System & Maintenance",
    "emoji": "🔋",
}


def _norm(s: str) -> str:
    return " ".join(s.lower().strip().split())


def _score_category(cat_keywords: List[str], tokens: List[str]) -> int:
    tset = set(tokens)
    score = 0
    for kw in cat_keywords:
        nkw = _norm(kw)
        # Allow multiword keywords by substring match against the joined token stream.
        if " " in nkw:
            joined = " ".join(tokens)
            if nkw in joined:
                score += 2
        else:
            if nkw in tset:
                score += 2
            # also allow simple substring hits within tokens (e.g., "trader" -> "trade")
            if any(nkw in tok for tok in tokens):
                score += 1
    return score


def _collect_tokens(scan: Dict[str, Any]) -> List[str]:
    tokens: List[str] = []

    # Raw theme keywords
    for th in scan.get("themes", []) or []:
        for kw in (th.get("keywords") or []):
            if isinstance(kw, str) and kw.strip():
                tokens.append(_norm(kw))
        # Allow theme label to participate too
        lbl = th.get("label")
        if isinstance(lbl, str) and lbl.strip():
            tokens.extend(_norm(lbl).split())

    # Project names
    proj = scan.get("projects", {}) or {}
    for p in proj.get("projects", []) or []:
        name = p.get("name")
        if isinstance(name, str) and name.strip():
            tokens.extend(_norm(name).replace("-", " ").replace("_", " ").split())
    for name in proj.get("other_top_level_folders", []) or []:
        if isinstance(name, str) and name.strip():
            tokens.extend(_norm(name).replace("-", " ").replace("_", " ").split())

    # Signals (competitor names)
    sig = scan.get("signals", {}) or {}
    for name in sig.get("competitor_names", []) or []:
        if isinstance(name, str) and name.strip():
            tokens.extend(_norm(name).replace("-", " ").replace("_", " ").split())

    # De-dupe while preserving order
    seen = set()
    out: List[str] = []
    for t in tokens:
        if t and t not in seen:
            out.append(t)
            seen.add(t)
    return out


def cluster(scan: Dict[str, Any], max_groups: int = 6) -> Dict[str, Any]:
    workspace = scan.get("workspace")
    tokens = _collect_tokens(scan)

    # Build candidate groups based on pattern scores.
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for cid, cname, emoji, kws in CATEGORY_PATTERNS:
        score = _score_category(kws, tokens)
        if score <= 0:
            continue
        scored.append(
            (
                score,
                {
                    "id": cid,
                    "name": cname,
                    "emoji": emoji,
                    "items": [],
                    "evidence": {"score": score, "matched_keywords": kws},
                },
            )
        )

    # Projects become their own group only if no other groups were found,
    # or if there are lots of projects (keeps it personal and not overly generic).
    projects = scan.get("projects", {}) or {}
    project_names = [p.get("name") for p in (projects.get("projects", []) or []) if isinstance(p.get("name"), str)]
    if project_names:
        # Add projects as items to Product Development if it exists; otherwise create a Projects group.
        product_group = None
        for _, g in scored:
            if g["id"] in {"product_dev"}:
                product_group = g
                break
        if product_group is not None:
            product_group["items"].extend(sorted(set(project_names))[:25])
        else:
            scored.append(
                (
                    1,
                    {
                        "id": "projects",
                        "name": "Projects",
                        "emoji": "📦",
                        "items": sorted(set(project_names))[:25],
                        "evidence": {"score": 1, "matched_keywords": ["projects/"]},
                    },
                )
            )

    # Competitor names become items inside Competitor Intelligence.
    comp_names = (scan.get("signals", {}) or {}).get("competitor_names", []) or []
    for _, g in scored:
        if g["id"] == "competitors" and comp_names:
            g["items"].extend(comp_names[:10])

    # Always include System & Maintenance group, and annotate detected existing checks.
    detected_existing = ((scan.get("signals", {}) or {}).get("detected_existing") or {})
    system_items = []
    for k in ["battery_monitor", "daily_briefing", "memory_curator"]:
        if detected_existing.get(k) is True:
            system_items.append({"id": k, "status": "active"})
        else:
            system_items.append({"id": k, "status": "suggested"})

    system_group = {
        **SYSTEM_GROUP,
        "items": system_items,
        "evidence": {"detected_existing": detected_existing},
    }

    # Sort by score descending, keep top N-1 (reserve slot for system group).
    scored.sort(key=lambda x: x[0], reverse=True)
    kept = [g for _, g in scored][: max(0, max_groups - 1)]

    # If we have no emergent groups, return only system.
    groups = kept + [system_group]

    return {
        "schema_version": "1.0",
        "clustered_at": datetime.now(timezone.utc).isoformat(),
        "workspace": workspace,
        "groups": groups,
        "meta": {"token_count": len(tokens), "max_groups": max_groups},
    }


def format_table(result: Dict[str, Any]) -> str:
    """Format cluster output as a compact markdown table."""
    lines = []
    lines.append("**🤖 Automation Discovery**")
    lines.append("")
    lines.append("| Group | Items | Action |")
    lines.append("|-------|-------|--------|")
    
    for group in result.get("groups", []):
        emoji = group.get("emoji", "📁")
        name = group.get("name", "Unknown")
        gid = group.get("id", "")
        items = group.get("items", [])
        
        # Build items string
        if gid == "system_maintenance":
            item_strs = []
            for item in items:
                if isinstance(item, dict):
                    item_id = item.get("id", "").replace("_", " ").title()
                    status = item.get("status", "")
                    if status == "active":
                        item_strs.append(f"✅ {item_id}")
                    else:
                        item_strs.append(f"☐ {item_id}")
            items_str = ", ".join(item_strs) if item_strs else "—"
            action = "—"
        elif items:
            # Show max 3 items compactly
            str_items = [i for i in items[:3] if isinstance(i, str)]
            items_str = ", ".join(str_items)[:30]
            if len(items) > 3:
                items_str += f" +{len(items)-3}"
            action = "☐ Enable?"
        else:
            items_str = "—"
            action = "☐ Enable?"
        
        lines.append(f"| {emoji} {name} | {items_str} | {action} |")
    
    lines.append("")
    lines.append(f"*{len(result.get('groups', []))} groups detected*")
    
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="Path to scan-workspace JSON")
    ap.add_argument("--stdin", action="store_true", help="Read scan JSON from stdin")
    ap.add_argument("--pretty", action="store_true")
    ap.add_argument("--table", action="store_true", help="Output as human-readable table")
    ap.add_argument("--max-groups", type=int, default=6)
    args = ap.parse_args()

    if not args.input and not args.stdin:
        ap.error("Provide --input or --stdin")

    if args.stdin:
        scan = json.load(sys.stdin)
    else:
        with open(args.input, "r", encoding="utf-8") as f:
            scan = json.load(f)

    out = cluster(scan, max_groups=max(3, min(args.max_groups, 6)))

    if args.table:
        # Show JSON first, then table summary at end
        print(json.dumps(out, indent=2, sort_keys=False))
        print("\n")
        print(format_table(out))
    elif args.pretty:
        print(json.dumps(out, indent=2, sort_keys=False))
    else:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
