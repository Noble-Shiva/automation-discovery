#!/usr/bin/env python3
"""scan-workspace.py

Scans an OpenClaw workspace and outputs JSON findings for automation discovery.

Design goals:
- Read-only scanning
- Fast, local-only
- Conservative parsing (signals, not conclusions)
- Stable, machine-readable JSON

Upgrade (Emergent Groups):
- Extract recurring keywords/topics into a `themes` array that downstream logic
  can cluster into natural groups.

Usage:
  python3 scan-workspace.py --workspace /home/virus/.openclaw/workspace
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_EXCLUDE_DIRS = {
    ".git",
    ".clawhub",
    ".smart-router",
    ".GCC",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
}

COMPETITOR_LINE_RE = re.compile(r"\bcompetitor(s)?\b", re.IGNORECASE)
WATCHLIST_LINE_RE = re.compile(r"\bwatch\s*list\b|\bcompetitor\s*watch\b", re.IGNORECASE)

# Very lightweight extraction after keywords. Example:
#   "Competitor Watch: MyClaw, Team9" -> ["MyClaw", "Team9"]
AFTER_COLON_SPLIT_RE = re.compile(r"^.*?:\s*(.*)$")

# Rough keyword extraction: stopwords tuned for personal workspace notes.
STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "doing",
    "down",
    "during",
    "each",
    "few",
    "for",
    "from",
    "further",
    "had",
    "has",
    "have",
    "having",
    "he",
    "her",
    "here",
    "hers",
    "herself",
    "him",
    "himself",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "itself",
    "just",
    "me",
    "more",
    "most",
    "my",
    "myself",
    "no",
    "nor",
    "not",
    "now",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "our",
    "ours",
    "ourselves",
    "out",
    "over",
    "own",
    "s",
    "same",
    "she",
    "should",
    "so",
    "some",
    "such",
    "t",
    "than",
    "that",
    "the",
    "their",
    "theirs",
    "them",
    "themselves",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "very",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "whom",
    "why",
    "will",
    "with",
    "you",
    "your",
    "yours",
    "yourself",
    "yourselves",
    # common workspace fluff
    "todo",
    "note",
    "notes",
    "update",
    "updates",
    "wip",
    "tbd",
    "n",
    "a",
    "ok",
    "yes",
    "no",
    "today",
    "tomorrow",
    "yesterday",
}

# Used to strip markdown noise and URLs.
MD_CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
MD_INLINE_CODE_RE = re.compile(r"`[^`]+`")
URL_RE = re.compile(r"https?://\S+")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_\-]{2,}")


CATEGORY_SEEDS: Dict[str, Dict[str, Any]] = {
    "trading_markets": {
        "label": "Trading/Markets",
        "keywords": {"trade", "trading", "stock", "stocks", "options", "market", "markets", "portfolio", "crypto", "futures"},
    },
    "content_writing": {
        "label": "Content/Writing",
        "keywords": {"blog", "content", "post", "article", "writing", "draft", "publish", "newsletter", "seo"},
    },
    "competitors": {
        "label": "Competitors",
        "keywords": {"competitor", "competitors", "rival", "rivals", "alternative", "alternatives", "vs", "watchlist", "watch"},
    },
    "health_fitness": {
        "label": "Health/Fitness",
        "keywords": {"workout", "health", "fitness", "gym", "run", "running", "sleep", "steps"},
    },
    "social": {
        "label": "Social",
        "keywords": {"twitter", "x", "linkedin", "social", "engagement", "followers"},
    },
    "product_dev": {
        "label": "Product/Dev",
        "keywords": {"spec", "roadmap", "feature", "bug", "bugs", "issue", "issues", "jira", "pr", "release", "deploy"},
    },
}


@dataclass
class MemoryFindings:
    exists: bool
    dir: str
    files: List[Dict[str, Any]]
    keyword_hits: Dict[str, Any]


@dataclass
class ProjectFindings:
    exists: bool
    dir: str
    projects: List[Dict[str, Any]]
    other_top_level_folders: List[str]


@dataclass
class HeartbeatFindings:
    exists: bool
    path: str
    size_bytes: Optional[int]
    checks: List[str]
    has_section_automation_discovery: bool


@dataclass
class ScanOutput:
    schema_version: str
    scanned_at: str
    workspace: str
    memory: MemoryFindings
    projects: ProjectFindings
    heartbeat: HeartbeatFindings
    themes: List[Dict[str, Any]]
    signals: Dict[str, Any]


def _safe_read_text(p: Path, max_bytes: int = 512_000) -> str:
    """Read text with a size cap to avoid huge files."""
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return ""
    if len(data) > max_bytes:
        data = data[:max_bytes]
    # best-effort decode
    return data.decode("utf-8", errors="replace")


def _list_md_files(dir_path: Path) -> List[Path]:
    if not dir_path.exists() or not dir_path.is_dir():
        return []
    return sorted([p for p in dir_path.glob("*.md") if p.is_file()])


def _file_meta(p: Path) -> Dict[str, Any]:
    st = p.stat()
    return {
        "path": str(p),
        "name": p.name,
        "size_bytes": st.st_size,
        "mtime": int(st.st_mtime),
    }


def _extract_competitor_names(lines: List[str]) -> List[str]:
    names: List[str] = []
    for line in lines:
        if not (COMPETITOR_LINE_RE.search(line) or WATCHLIST_LINE_RE.search(line)):
            continue
        # Try to extract after a colon
        m = AFTER_COLON_SPLIT_RE.match(line.strip())
        tail = m.group(1) if m else line
        # Remove leading keyword fragments
        tail = re.sub(r"(?i).*?(competitor(s)?|watch\s*list|competitor\s*watch)\b\s*", "", tail).strip()
        # Split on commas/semicolons/pipe
        parts = re.split(r"\s*[,;|]\s*", tail)
        for part in parts:
            part = part.strip(" -–—\t")
            # Drop obvious junk
            if not part or len(part) < 2:
                continue
            if part.lower() in {"yes", "no", "tbd", "n/a"}:
                continue
            # Keep only a short token span (avoid full sentences)
            part = " ".join(part.split()[:4])
            if part and part not in names:
                names.append(part)
    return names


def _clean_text_for_keywords(text: str) -> str:
    # Remove fenced code blocks first (often noise / stack traces)
    text = MD_CODE_FENCE_RE.sub(" ", text)
    text = MD_INLINE_CODE_RE.sub(" ", text)
    text = URL_RE.sub(" ", text)
    return text


def _tokenize_keywords(text: str) -> List[str]:
    text = _clean_text_for_keywords(text)
    toks: List[str] = []
    for m in WORD_RE.finditer(text):
        w = m.group(0).lower()
        w = w.strip("-_")
        if len(w) < 3:
            continue
        if w in STOPWORDS:
            continue
        # super-light normalization
        if w.endswith("'s"):
            w = w[:-2]
        if w.endswith("s") and len(w) > 4:
            # naive singularization ("markets"->"market")
            w = w[:-1]
        toks.append(w)
    return toks


def _keywords_from_project_name(name: str) -> List[str]:
    s = name.lower().replace("_", " ").replace("-", " ")
    parts = [p for p in s.split() if p and p not in STOPWORDS and len(p) >= 3]
    return parts


def scan_memory(workspace: Path) -> Tuple[MemoryFindings, List[str]]:
    mem_dir = workspace / "memory"
    files = _list_md_files(mem_dir)

    competitor_lines: List[Tuple[str, int, str]] = []
    competitor_names: List[str] = []
    all_text: List[str] = []

    for p in files:
        text = _safe_read_text(p)
        all_text.append(text)
        lines = text.splitlines()
        # capture lines mentioning competitors/watchlist
        for i, line in enumerate(lines, start=1):
            if COMPETITOR_LINE_RE.search(line) or WATCHLIST_LINE_RE.search(line):
                competitor_lines.append((p.name, i, line.strip()))
        # extract names opportunistically
        competitor_names = list(dict.fromkeys(competitor_names + _extract_competitor_names(lines)))

    findings = MemoryFindings(
        exists=mem_dir.exists() and mem_dir.is_dir(),
        dir=str(mem_dir),
        files=[_file_meta(p) for p in files],
        keyword_hits={
            "competitor_mentions": {
                "count": len(competitor_lines),
                "lines": [
                    {"file": f, "line": ln, "text": t}
                    for (f, ln, t) in competitor_lines[:50]
                ],
                "names": competitor_names,
            }
        },
    )

    return findings, all_text


def _list_projects(projects_dir: Path) -> List[Path]:
    if not projects_dir.exists() or not projects_dir.is_dir():
        return []
    return sorted([p for p in projects_dir.iterdir() if p.is_dir() and not p.name.startswith(".")])


def scan_projects(workspace: Path) -> ProjectFindings:
    projects_dir = workspace / "projects"
    projects = _list_projects(projects_dir)

    # Also list top-level folders as a secondary signal.
    other: List[str] = []
    for p in sorted(workspace.iterdir()):
        if not p.is_dir():
            continue
        if p.name.startswith("."):
            continue
        if p.name in {"skills", "memory", "projects", "tmp", "research"}:
            continue
        if p.name in DEFAULT_EXCLUDE_DIRS:
            continue
        other.append(p.name)

    return ProjectFindings(
        exists=projects_dir.exists() and projects_dir.is_dir(),
        dir=str(projects_dir),
        projects=[{"name": p.name, "path": str(p)} for p in projects],
        other_top_level_folders=other,
    )


def _parse_heartbeat_checks(text: str) -> List[str]:
    checks: List[str] = []
    for line in text.splitlines():
        s = line.strip()
        # Match markdown checkboxes, bullets, or numbered tasks
        if re.match(r"^[-*]\s*\[[ xX]\]\s+", s):
            checks.append(re.sub(r"^[-*]\s*\[[ xX]\]\s+", "", s))
        elif re.match(r"^[-*]\s+", s):
            # include simple bullet tasks too
            item = re.sub(r"^[-*]\s+", "", s)
            if item:
                checks.append(item)
    # de-dupe while preserving order
    return list(dict.fromkeys(checks))


def scan_heartbeat(workspace: Path) -> Tuple[HeartbeatFindings, str]:
    hb_path = workspace / "HEARTBEAT.md"
    if not hb_path.exists() or not hb_path.is_file():
        return (
            HeartbeatFindings(
                exists=False,
                path=str(hb_path),
                size_bytes=None,
                checks=[],
                has_section_automation_discovery=False,
            ),
            "",
        )

    text = _safe_read_text(hb_path, max_bytes=256_000)
    checks = _parse_heartbeat_checks(text)
    has_section = bool(re.search(r"^##\s+automation-discovery\b", text, flags=re.MULTILINE))

    return (
        HeartbeatFindings(
            exists=True,
            path=str(hb_path),
            size_bytes=hb_path.stat().st_size,
            checks=checks[:200],
            has_section_automation_discovery=has_section,
        ),
        text,
    )


def build_signals(memory: MemoryFindings, projects: ProjectFindings, heartbeat: HeartbeatFindings) -> Dict[str, Any]:
    competitor = memory.keyword_hits.get("competitor_mentions", {})
    competitor_names = competitor.get("names", []) if isinstance(competitor, dict) else []

    signals = {
        "has_memory": memory.exists and len(memory.files) > 0,
        "memory_file_count": len(memory.files),
        "has_projects": projects.exists and len(projects.projects) > 0,
        "project_count": len(projects.projects),
        "heartbeat_exists": heartbeat.exists,
        "heartbeat_check_count": len(heartbeat.checks),
        "competitor_mentions": int(competitor.get("count", 0) if isinstance(competitor, dict) else 0),
        "competitor_names": competitor_names,
        "detected_existing": {
            # best-effort signals for idempotence (string contains)
            "battery_monitor": any(re.search(r"\bbattery\b", c, re.IGNORECASE) for c in heartbeat.checks),
            "project_pulse": any(re.search(r"\bproject\s+pulse\b", c, re.IGNORECASE) for c in heartbeat.checks),
            "daily_briefing": any(re.search(r"\bdaily\s+brief(ing)?\b", c, re.IGNORECASE) for c in heartbeat.checks),
            "memory_curator": any(re.search(r"\bmemory\s+curator\b|\bcurate\s+memory\b", c, re.IGNORECASE) for c in heartbeat.checks),
            "competitor_watch": any(re.search(r"\bcompetitor\s+watch\b|\bwatch\s+competitor\b", c, re.IGNORECASE) for c in heartbeat.checks),
        },
    }
    return signals


def extract_themes(
    memory_texts: List[str],
    projects: ProjectFindings,
    heartbeat_text: str,
    signals: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Extract recurring keywords and bucket them into coarse categories.

    Output is intentionally conservative: it returns *themes* (topics and their
    supporting keywords/items) rather than direct automation recommendations.
    """

    counters = Counter()
    for txt in memory_texts:
        counters.update(_tokenize_keywords(txt))

    if heartbeat_text:
        counters.update(_tokenize_keywords(heartbeat_text))

    # Project/folder names are strong signals; include as "keywords" too.
    project_name_tokens: List[str] = []
    for p in projects.projects:
        project_name_tokens.extend(_keywords_from_project_name(p["name"]))
    for name in projects.other_top_level_folders:
        project_name_tokens.extend(_keywords_from_project_name(name))
    counters.update(project_name_tokens)

    # Prefer recurring terms: appear at least twice.
    recurring = {k: v for k, v in counters.items() if v >= 2}

    # Build per-category buckets.
    buckets: Dict[str, Dict[str, Any]] = {}
    for cid, meta in CATEGORY_SEEDS.items():
        buckets[cid] = {
            "id": cid,
            "label": meta["label"],
            "keywords": [],
            "items": [],
            "score": 0,
        }

    # Assign recurring tokens to buckets when they match seed keywords.
    for tok, cnt in sorted(recurring.items(), key=lambda kv: (-kv[1], kv[0])):
        for cid, meta in CATEGORY_SEEDS.items():
            if tok in meta["keywords"]:
                buckets[cid]["keywords"].append({"term": tok, "count": cnt})
                buckets[cid]["score"] += cnt

    # Add competitor names as items.
    comp_names = signals.get("competitor_names", []) or []
    if comp_names:
        buckets["competitors"]["items"].extend(comp_names[:10])
        buckets["competitors"]["score"] += max(2, len(comp_names))

    # Add project names as items to product/dev bucket (personal and concrete).
    proj_names = [p["name"] for p in (projects.projects or [])][:25]
    if proj_names:
        buckets["product_dev"]["items"].extend(proj_names)
        buckets["product_dev"]["score"] += max(2, len(proj_names))

    # General top keywords for downstream personalization.
    top_keywords = [
        {"term": term, "count": count}
        for term, count in counters.most_common(30)
        if term not in STOPWORDS
    ]

    themes: List[Dict[str, Any]] = []
    for cid, th in buckets.items():
        # Only include non-empty buckets (system group is universal but handled downstream).
        if th["score"] <= 0 and not th["items"] and not th["keywords"]:
            continue
        # Flatten keyword objects to terms for compatibility, but keep counts.
        themes.append(
            {
                "id": th["id"],
                "label": th["label"],
                "keywords": [k["term"] for k in th["keywords"]][:20],
                "keyword_counts": th["keywords"][:20],
                "items": th["items"][:25],
                "score": th["score"],
            }
        )

    # Attach a general theme as well, to preserve raw signal richness.
    themes.append(
        {
            "id": "top_keywords",
            "label": "Top Keywords",
            "keywords": [k["term"] for k in top_keywords[:20]],
            "keyword_counts": top_keywords[:20],
            "items": [],
            "score": sum(k["count"] for k in top_keywords[:10]),
        }
    )

    # Sort deterministically.
    themes.sort(key=lambda t: (-int(t.get("score", 0)), str(t.get("id"))))
    return themes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=os.environ.get("OPENCLOW_WORKSPACE", "/home/virus/.openclaw/workspace"))
    ap.add_argument("--pretty", action="store_true", help="Pretty-print JSON")
    args = ap.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()

    mem, mem_texts = scan_memory(workspace)
    proj = scan_projects(workspace)
    hb, hb_text = scan_heartbeat(workspace)

    signals = build_signals(mem, proj, hb)
    themes = extract_themes(mem_texts, proj, hb_text, signals)

    out = ScanOutput(
        schema_version="1.1",
        scanned_at=datetime.now(timezone.utc).isoformat(),
        workspace=str(workspace),
        memory=mem,
        projects=proj,
        heartbeat=hb,
        themes=themes,
        signals=signals,
    )

    payload = asdict(out)
    if args.pretty:
        print(json.dumps(payload, indent=2, sort_keys=False))
    else:
        print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
