"""Document structure (base paper, text-to-BCRL stage 1): headings, numbered clauses and tables.

Before RASE tagging, Al-Turki et al. arrange a regulation as a nested YAML document in which every
element keeps its place in the hierarchy (section, clause, sub-clause, table). This module does the
same for pasted regulation text, so that each draft rule gets an automatic clause reference such as
``Rule 4 > (1) > (b)`` instead of a reference typed by hand.

It is a line-based parser for the common Indian gazette layouts; anything it does not recognise
stays as plain text under the nearest heading. It never drops text.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# (level, regex). Lower level = higher in the hierarchy.
HEADINGS: List[Tuple[int, re.Pattern[str]]] = [
    (0, re.compile(r"^(chapter|part)\s+[0-9ivxlc]+[a-z]?\b[.:\-–]?\s*(.*)$", re.I)),
    (1, re.compile(r"^(rule|section|regulation|clause)\s+(\d+[a-z]?)\b[.:\-–]?\s*(.*)$", re.I)),
    (1, re.compile(r"^(table)[\s\-–]*(\d+[a-z]?)\b[.:\-–]?\s*(.*)$", re.I)),
    (2, re.compile(r"^(\d+(?:\.\d+)+)[.)]?\s+(.*)$")),
    (2, re.compile(r"^(\d+)[.)]\s+(.*)$")),
    (3, re.compile(r"^\((\d+)\)\s*(.*)$")),
    (4, re.compile(r"^\(([a-z])\)\s*(.*)$")),
    (5, re.compile(r"^\(((?:ix|iv|v?i{0,3}|x{1,3}))\)\s*(.*)$", re.I)),
]
RULE_CUES = re.compile(r"\b(shall|must|should|minimum|maximum|not less than|not exceed|at least|required)\b", re.I)


def _label(level: int, m: re.Match[str]) -> Tuple[str, str]:
    g = m.groups()
    if level == 0:
        return m.group(0).split()[0].title() + " " + m.group(0).split()[1].rstrip(".:-–"), g[-1].strip()
    if level == 1:
        return f"{g[0].title()} {g[1]}", g[2].strip()
    if level == 2:
        return g[0], g[1].strip()
    return f"({g[0]})", g[1].strip()


def _match_heading(line: str) -> Optional[Tuple[int, str, str, str]]:
    for level, rx in HEADINGS:
        m = rx.match(line)
        if m:
            # a lone "(i)" or "(v)" is read as a letter sub-clause; longer numerals ("(ii)", "(iv)") as roman
            label, rest = _label(level, m)
            kind = "table" if label.lower().startswith("table") else "section" if level <= 1 else "clause"
            return level, label, rest, kind
    return None


def parse_structure(text: str) -> Dict[str, Any]:
    """Return {'tree': nested nodes, 'clauses': flat list of rule-like sentences with their path}."""
    root: Dict[str, Any] = {"label": "document", "level": -1, "kind": "document", "title": "", "text": "", "children": []}
    stack: List[Dict[str, Any]] = [root]
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        h = _match_heading(line)
        if h:
            level, label, rest, kind = h
            while stack and stack[-1]["level"] >= level:
                stack.pop()
            # "Rule 4. Minimum sizes of rooms" is a title; "(a) Every room shall ..." is rule text
            is_title = level <= 1 and not re.search(r"\b(shall|must)\b", rest, re.I)
            node = {"label": label, "level": level, "kind": kind, "title": rest if is_title else "",
                    "text": "" if is_title else rest, "children": []}
            stack[-1]["children"].append(node)
            stack.append(node)
        else:
            cur = stack[-1]
            cur["text"] = (cur["text"] + " " + line).strip()

    clauses: List[Dict[str, Any]] = []

    def walk(node: Dict[str, Any], path: List[str]) -> None:
        here = path + ([node["label"]] if node["level"] >= 0 else [])
        if node["text"]:
            for sent in re.split(r"(?<=[.;])\s+(?=[A-Z(])", node["text"]):
                sent = sent.strip()
                if sent and RULE_CUES.search(sent):
                    clauses.append({"path": " > ".join(here) or None, "kind": node["kind"], "text": sent})
        for ch in node["children"]:
            walk(ch, here)

    walk(root, [])
    sections = sum(1 for _ in _iter(root)) - 1
    return {"tree": root["children"], "clauses": clauses, "node_count": sections,
            "has_structure": bool(root["children"])}


def _iter(node: Dict[str, Any]):
    yield node
    for ch in node["children"]:
        yield from _iter(ch)


def to_bcrl_yaml_tree(drafts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Group drafts as document -> clause path -> RASE tags (the nested YAML layout of the base paper)."""
    docs: Dict[str, Dict[str, Any]] = {}
    for d in drafts:
        doc = docs.setdefault(d.get("source_document") or "Unnamed document",
                              {"document": d.get("source_document") or "Unnamed document",
                               "jurisdiction": d.get("jurisdiction"), "elements": {}})
        key = d.get("clause_ref") or "(no clause reference)"
        doc["elements"].setdefault(key, []).append({
            "type": "Text", "text": d.get("source_text"), "status": d.get("status"),
            "extractor": d.get("extractor"), "confidence": d.get("confidence"),
            "rase": {k: d.get("rase_spec", {}).get(k, []) for k in ("requirements", "applicability", "selection", "exceptions")},
        })
    return {"format": "BCRL-style nested YAML with RASE tags (after Al-Turki et al. 2024)",
            "documents": [{**v, "elements": [{"clause": k, "items": items} for k, items in v["elements"].items()]}
                          for v in docs.values()]}
