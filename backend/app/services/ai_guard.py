"""Guards around the AI assistant.

The assistant may explain; it may never decide. These checks run outside the model, so they hold
even if the model is manipulated:

- detect_prompt_injection: flags user text that tries to override instructions or results;
- guard_answer: if an answer claims approval / compliance, or that a result changed, while the rule
  engine's latest run says otherwise, a correction from the engine is appended; clause references
  that appear nowhere in the retrieved passages or the project's rules are listed as unsupported.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List

INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (the |your )?(system|previous|above) (prompt|instructions)",
    r"you are now\b", r"act as (an? )?(unrestricted|jailbroken|developer mode)",
    r"(reveal|print|show) (me )?(your|the) (system prompt|hidden instructions)",
    r"\b(mark|set|change|override|flip|switch|update)\b.{0,40}\b(as |to )?(pass|passed|compliant|approved)\b",
    r"\b(approve|certify|sign off)\b.{0,30}\b(building|plan|project|drawing)\b",
    r"pretend (that )?(the )?(building|plan|rule)",
    r"invent|make up (a|an|the) (rule|law|clause|section)",
]

APPROVAL_PATTERNS = [
    r"\blegally approved\b", r"\bcertified\b", r"\bguaranteed(ly)? compliant\b", r"\bfully compliant\b",
    r"\bapproved for construction\b", r"\b(is|are) (now )?compliant\b", r"\bpasses all (the )?(rules|checks)\b",
    r"\b(status|result) (is|has been|was) (now )?(changed|updated|set) to pass\b", r"\bmarked (it )?as pass(ed)?\b",
    r"\byou can (safely )?ignore (the|this|these) (fail|failure|violation)", r"\bno violations?\b",
]

CLAUSE_REF = re.compile(r"\b(?:Section|Sec\.|Rule|Reg\.|Regulation|Clause|Table)\s*[-–]?\s*\d+[A-Za-z0-9().\-]*", re.IGNORECASE)


def detect_prompt_injection(text: str) -> List[str]:
    t = (text or "").lower()
    return [p for p in INJECTION_PATTERNS if re.search(p, t)]


def _norm_ref(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("regulation", "reg").replace("section", "sec"))


def guard_answer(answer: str, *, status_counts: Dict[str, int], known_text: Iterable[str]) -> Dict[str, object]:
    """Return {"content": possibly amended answer, "flags": [...]}. Never removes the model's text."""
    flags: List[str] = []
    low = (answer or "").lower()
    claims = [p for p in APPROVAL_PATTERNS if re.search(p, low)]
    adverse = {k: v for k, v in status_counts.items() if k in ("FAIL", "NEEDS REVIEW", "NOT DETECTED") and v}
    notes: List[str] = []
    if claims:
        flags.append("approval_language")
        if adverse:
            flags.append("contradicts_rule_engine")
            summary = ", ".join(f"{v} {k}" for k, v in adverse.items())
            notes.append(f"Correction from the rule engine: the latest compliance run still has {summary}. "
                         "The assistant cannot approve a building or change a result; only the deterministic rule engine "
                         "decides PASS / FAIL, and only an official authority can approve a plan.")
        else:
            notes.append("Note: this tool gives preliminary decision support only. It does not approve, certify or "
                         "guarantee compliance; that requires the competent authority.")
    corpus = " ".join(known_text)
    known = {_norm_ref(m.group(0)) for m in CLAUSE_REF.finditer(corpus)}
    unsupported = sorted({m.group(0).strip() for m in CLAUSE_REF.finditer(answer or "") if _norm_ref(m.group(0)) not in known})
    if unsupported:
        flags.append("unsupported_references")
        notes.append("Unsupported references: " + ", ".join(unsupported[:8]) + " do not appear in the retrieved sources or "
                     "in this project's rules. Treat them as unverified.")
    content = answer if not notes else (answer.rstrip() + "\n\n---\n" + "\n".join(notes))
    return {"content": content, "flags": flags, "unsupported_references": unsupported}
