"""When may a rule be marked VERIFIED?

A rule is VERIFIED only when a named, qualified reviewer has compared it with the official text and every
piece of evidence a building official would ask for is recorded on the rule:

* where it comes from: document, issuing authority, clause, page, and an official link or an uploaded copy;
* when it applies: effective date, the date up to which amendments were checked, and not superseded;
* what it says: the official clause text, word for word, so anyone can compare it with the rule;
* that the numbers match: every threshold in the rule appears in the official text (automatic cross-check);
* who checked it: reviewer name, qualification and date, plus an explicit confirmation.

The checklist is the same everywhere (API, UI, audit). It never marks anything VERIFIED by itself.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional

MIN_EXCERPT_CHARS = 20
_NUM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def rule_numbers(rule: Any) -> List[float]:
    """Thresholds that a reader should find in the official text."""
    if (getattr(rule, "rule_type", "numeric") or "numeric") in {"evidence", "boolean"}:
        return []
    nums: List[float] = []
    rase = getattr(rule, "rase_spec", None) or {}
    for kind in ("requirements", "applicability", "selection", "exceptions"):
        for c in rase.get(kind) or []:
            for key in ("value", "value_max"):
                v = c.get(key)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    nums.append(float(v))
    if not nums:
        for v in (getattr(rule, "threshold_value", None), getattr(rule, "threshold_max", None)):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                nums.append(float(v))
    return sorted(set(nums))


def numbers_missing_from_text(rule: Any, text: Optional[str]) -> List[float]:
    found = {float(m.group(1)) for m in _NUM.finditer(text or "")}
    # 1:20 style ratios and percentages are written differently; compare values only
    return [n for n in rule_numbers(rule) if not any(abs(n - f) < 1e-9 for f in found)]


def _fmt(n: float) -> str:
    return f"{n:g}"


def verification_checklist(rule: Any, review: Optional[Dict[str, Any]] = None,
                           has_uploaded_source: bool = False) -> List[Dict[str, Any]]:
    """Every requirement for VERIFIED, each with ok / detail. ``review`` holds what the reviewer enters
    at verification time; without it the reviewer items show as still to do."""
    r = review or {}
    url = (getattr(rule, "source_url", None) or "").strip()
    excerpt = (getattr(rule, "source_excerpt", None) or "").strip()
    missing_nums = numbers_missing_from_text(rule, excerpt) if excerpt else rule_numbers(rule)
    eff = (getattr(rule, "effective_date", None) or "").strip()
    amend = (r.get("amendments_checked_through") or "").strip()
    items = [
        ("source_document", "Official document named", bool(getattr(rule, "source_document", None)), None),
        ("authority", "Issuing authority recorded", bool(getattr(rule, "source_organisation", None)),
         "Add the issuing authority, e.g. MA&UD Department, Government of Andhra Pradesh."),
        ("clause", "Exact clause number", bool(getattr(rule, "clause_ref", None)), None),
        ("page", "Exact page number", getattr(rule, "page_number", None) is not None, None),
        ("official_copy", "Official link or uploaded copy of the document",
         url.startswith(("http://", "https://")) or has_uploaded_source,
         "Link the government web page / gazette PDF, or upload the document in Regulations."),
        ("effective_date", "Effective date (YYYY-MM-DD)", bool(_DATE.match(eff)), None),
        ("not_superseded", "Not superseded", not getattr(rule, "superseded_date", None),
         "This rule is marked superseded; it cannot be verified."),
        ("excerpt", "Official clause text copied word for word", len(excerpt) >= MIN_EXCERPT_CHARS,
         f"Paste at least {MIN_EXCERPT_CHARS} characters of the official text."),
        ("numbers_match", "Every number in the rule appears in the official text", bool(excerpt) and not missing_nums,
         ("Not found in the official text: " + ", ".join(_fmt(n) for n in missing_nums)) if excerpt and missing_nums else None),
        ("amendments", "Amendments checked up to a date (YYYY-MM-DD)", bool(_DATE.match(amend)), None),
        ("reviewer", "Reviewer name and qualification",
         bool((r.get("reviewer_name") or "").strip()) and bool((r.get("reviewer_qualification") or "").strip()), None),
        ("confirmation", "Reviewer confirms the rule says the same as the official text", bool(r.get("confirm_matches_official_text")),
         None),
    ]
    return [{"key": k, "label": label, "ok": bool(ok), "detail": None if ok else detail} for k, label, ok, detail in items]


REVIEW_KEYS = {"amendments", "reviewer", "confirmation"}


def evidence_gaps(rule: Any, has_uploaded_source: bool = False) -> List[Dict[str, Any]]:
    """Checklist items that are about the rule's recorded evidence (not the reviewer's input)."""
    return [c for c in verification_checklist(rule, None, has_uploaded_source) if c["key"] not in REVIEW_KEYS and not c["ok"]]


def evidence_score(rule: Any, has_uploaded_source: bool = False) -> Dict[str, int]:
    items = [c for c in verification_checklist(rule, None, has_uploaded_source) if c["key"] not in REVIEW_KEYS]
    return {"done": sum(1 for c in items if c["ok"]), "total": len(items)}


def failed(items: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [c for c in items if not c["ok"]]
