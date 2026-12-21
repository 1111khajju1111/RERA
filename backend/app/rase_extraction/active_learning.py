"""Progressive active learning for regulation text -> RASE (base paper Sec. III-C, adapted).

Al-Turki et al. (IEEE Access 2024) improve GPT-4o by repeating four steps:
predict -> score each prediction and split into a High / Low confidence pool (70 % threshold)
-> expert corrects the reviewed pool -> add the corrected pairs to the training data and fine-tune again.

Hosted Groq models cannot be fine-tuned, and a small team cannot pay for GPT-4o fine-tuning, so the
same loop is implemented with two learners that improve *without* changing model weights:

* **Learned phrase lexicon** for the rule-based converter: every expert-approved rule teaches the
  converter the words that name a quantity ("passage" -> corridor_width_m). Only unambiguous words
  are kept. This learner runs offline, so the learning curve can be measured (experiment E4).
* **Retrieved few-shot examples** for the LLM converter: the k approved rules most similar to the
  new clause are placed in the prompt (in-context learning instead of fine-tuning).

Ground truth for a deployment has no reference answer, so the confidence used for pooling is a
*proxy* computed from the prediction itself (schema validity, numbers grounded in the text, numbers
left unexplained, exception words not encoded, agreement between two converters). Experiment E4
checks whether this proxy actually separates good from bad predictions.

Approved rules are the only training signal. Rejected drafts and unreviewed drafts never teach.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from app.compliance.rase import validate_rase
from app.rase_extraction import heuristic

HIGH_CONFIDENCE_THRESHOLD = 0.70  # same threshold as the base paper's High Confidence pool
KINDS = ("requirements", "applicability", "selection", "exceptions")
BOOL_OPS = {"is_true", "is_false", "exists"}

# Words that never identify a quantity on their own (comparators, units, fillers, context nouns).
STOPWORDS = {
    "shall", "should", "must", "will", "may", "be", "is", "are", "was", "not", "no", "nor", "less", "more", "than",
    "minimum", "maximum", "min", "max", "least", "most", "atleast", "at", "of", "the", "a", "an", "in", "for", "to",
    "and", "or", "with", "every", "each", "any", "all", "have", "has", "having", "provided", "provide", "which",
    "where", "such", "its", "their", "his", "her", "clear", "width", "wide", "widths", "area", "areas", "height",
    "high", "length", "long", "depth", "deep", "size", "dimension", "dimensions", "metres", "meters", "metre",
    "meter", "sq", "sqm", "cm", "mm", "percent", "per", "cent", "building", "buildings", "rule", "rules", "table",
    "kept", "maintained", "given", "there", "this", "that", "these", "those", "from", "on", "case", "cases",
    "other", "under", "below", "above", "up", "upto", "exceed", "exceeding", "exceeds", "required", "requirement",
    "dwelling", "unit", "units", "plot", "plots", "road", "roads", "residential", "educational", "commercial",
    "hotel", "hotels", "school", "schools", "apartment", "apartments", "individual", "it", "by", "as", "into",
    "within", "less", "lower", "narrower", "smaller", "greater", "larger", "wider", "taller", "lesser", "also",
    "least", "permitted", "allowed", "permissible", "total", "net", "gross", "said", "same", "one", "two",
    "storey", "storeys", "floor", "floors", "level", "levels", "type", "category", "use", "used", "new",
    "number", "left", "open", "kept", "sky",
}

_NUM_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)")
_NUM_WITH_UNIT_RE = re.compile(heuristic.NUM + r"\s*" + heuristic.UNIT_RE)
_EXCEPTION_RE = re.compile(r"\b(except|unless|provided that|shall not apply|exempt(ed)?)\b")
_WORD_RE = re.compile(r"[a-z][a-z-]+")


# ---------------------------------------------------------------------------
# Training examples (expert-approved pairs)
# ---------------------------------------------------------------------------

def _clauses(rase: Optional[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    return [(k, c) for k in KINDS for c in ((rase or {}).get(k) or []) if isinstance(c, dict)]


def _num_equal(a: Any, b: Any) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def content_words(text: str) -> List[str]:
    return [w for w in _WORD_RE.findall(text.lower()) if len(w) >= 3 and w not in STOPWORDS]


def _window_before(low: str, start: int, max_words: int = 12) -> str:
    """Words between the previous number (or sentence start) and position ``start``."""
    left = low[:start]
    cut = max(left.rfind("."), left.rfind(";"))
    prev_num = None
    for m in _NUM_RE.finditer(left):
        prev_num = m.end()
    if prev_num is not None and prev_num > cut:
        cut = prev_num
    seg = left[cut + 1:] if cut >= 0 else left
    return " ".join(seg.split()[-max_words:])


def learn_lexicon(examples: Iterable[Dict[str, Any]], min_support: int = 1) -> Dict[str, Dict[str, Any]]:
    """Learn word -> parameter cues from approved (text, rase) pairs.

    For every numeric requirement in an approved rule, look at the words just before its number in the
    source text. If the built-in patterns already name the right quantity there is nothing to learn;
    otherwise each content word in that window votes for the parameter. Words that ever vote for two
    different parameters are dropped as ambiguous.
    """
    votes: Dict[str, Counter] = defaultdict(Counter)
    units: Dict[str, str] = {}
    for ex in examples:
        text, rase = ex.get("text") or "", ex.get("rase") or {}
        low = text.lower()
        for kind, c in _clauses(rase):
            if kind != "requirements" or c.get("op") in BOOL_OPS or not c.get("param"):
                continue
            param = str(c["param"])
            if param.startswith("context."):
                continue
            for m in _NUM_RE.finditer(low):
                if not _num_equal(m.group(1), c.get("value")):
                    continue
                window = _window_before(low, m.start())
                built_in = heuristic._param_for(window, heuristic.PARAM_PATTERNS)
                if built_in and built_in[0] == param:
                    break
                for w in set(content_words(window)):
                    votes[w][param] += 1
                units[param] = c.get("unit") or units.get(param, "")
                break
    lexicon: Dict[str, Dict[str, Any]] = {}
    for word, counter in votes.items():
        if len(counter) != 1:
            continue  # ambiguous: names more than one quantity
        param, support = counter.most_common(1)[0]
        if support >= min_support:
            lexicon[word] = {"param": param, "unit": units.get(param, ""), "support": support}
    return dict(sorted(lexicon.items()))


def lexicon_patterns(lexicon: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, str]]:
    """Lexicon as (regex, param, unit) rows that rank *after* the built-in patterns."""
    rows = sorted(lexicon.items(), key=lambda kv: (-kv[1]["support"], kv[0]))
    return [(rf"\b{re.escape(w)}s?\b", v["param"], v["unit"] or "m") for w, v in rows]


def extract_with_lexicon(text: str, lexicon: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    return heuristic.extract(text, extra_patterns=lexicon_patterns(lexicon or {}))


def select_examples(text: str, bank: Sequence[Dict[str, Any]], k: int = 4) -> List[Dict[str, Any]]:
    """The k approved examples whose wording is most similar to ``text`` (Jaccard over content words)."""
    q = set(content_words(text))
    if not q or not bank:
        return []
    scored = []
    for ex in bank:
        w = set(content_words(ex.get("text") or ""))
        if not w:
            continue
        j = len(q & w) / len(q | w)
        if j > 0:
            scored.append((j, ex))
    scored.sort(key=lambda t: -t[0])
    return [ex for _, ex in scored[:k]]


# ---------------------------------------------------------------------------
# Confidence (proxy, no reference answer needed)
# ---------------------------------------------------------------------------

def confidence(text: str, rase: Optional[Dict[str, Any]], other: Optional[Dict[str, Any]] = None,
               threshold: float = HIGH_CONFIDENCE_THRESHOLD) -> Dict[str, Any]:
    """Score one prediction between 0 and 1 and place it in the High or Low pool.

    Signals (each 0..1, averaged):
      grounded   – numeric values in the rule that literally appear in the clause (invented numbers are a red flag)
      coverage   – numbers-with-units in the clause that some rule part explains (unmapped numbers mean missed parts)
      exceptions – 0 when the clause has exception words ("except", "provided that") but no exception is encoded
      agreement  – structural similarity to a second converter's output, when one is given
    An invalid or empty rule is capped at 0.3.
    """
    low = text.lower()
    clauses = _clauses(rase)
    errors = validate_rase(rase) if rase else ["empty"]
    has_req = bool((rase or {}).get("requirements"))
    nums_in_rule: List[float] = []
    for _, c in clauses:
        for key in ("value", "value_max"):
            v = c.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                nums_in_rule.append(float(v))
    text_nums = [float(m.group(1)) for m in _NUM_RE.finditer(low)]
    grounded = (sum(any(_num_equal(v, t) for t in text_nums) for v in nums_in_rule) / len(nums_in_rule)) if nums_in_rule else 1.0
    unit_nums = [float(m.group(1)) for m in _NUM_WITH_UNIT_RE.finditer(low)]
    coverage = (sum(any(_num_equal(t, v) for v in nums_in_rule) for t in unit_nums) / len(unit_nums)) if unit_nums else 1.0
    exceptions = 0.0 if (_EXCEPTION_RE.search(low) and not (rase or {}).get("exceptions")) else 1.0
    signals: Dict[str, float] = {"grounded": round(grounded, 4), "coverage": round(coverage, 4), "exceptions": exceptions}
    if other is not None:
        from app.rase_extraction.metrics import structural_similarity
        signals["agreement"] = round(structural_similarity(rase, other)["similarity"], 4)
    score = sum(signals.values()) / len(signals)
    valid = not errors and has_req
    if not valid:
        score = min(score, 0.3)
    score = round(score, 4)
    reasons: List[str] = []
    if not valid:
        reasons.append("The rule is incomplete or invalid." if has_req else "No requirement was found.")
    if grounded < 1:
        reasons.append("A number in the rule does not appear in the text.")
    if coverage < 1:
        reasons.append("Some numbers in the text are not used by any rule part.")
    if exceptions == 0:
        reasons.append("The text mentions an exception that is not encoded.")
    if "agreement" in signals and signals["agreement"] < 0.8:
        reasons.append("The two converters disagree.")
    return {"score": score, "pool": "HIGH" if score >= threshold else "LOW", "signals": signals,
            "valid": valid, "reasons": reasons, "threshold": threshold}


# ---------------------------------------------------------------------------
# Evaluation of the current learner (used by the API round and by experiment E4)
# ---------------------------------------------------------------------------

def evaluate_learner(records: Sequence[Dict[str, Any]], lexicon: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Run the rule-based converter + lexicon on reference records and return the standard metrics,
    plus how well the confidence pools separate correct from incorrect predictions."""
    from app.rase_extraction.metrics import clause_match, rase_extraction_metrics

    rows, pools = [], {"HIGH": [], "LOW": []}
    for r in records:
        pred = extract_with_lexicon(r["text"], lexicon)["rase"]
        conf = confidence(r["text"], pred)
        m = clause_match(pred, r["gold_rase"])
        pools[conf["pool"]].append(1.0 if m["exact"] else 0.0)
        rows.append({**r, "pred_rase": pred, "valid": conf["valid"]})
    res = rase_extraction_metrics(rows)
    res["pools"] = {p: {"n": len(v), "exact_rate": (round(sum(v) / len(v), 4) if v else None)} for p, v in pools.items()}
    return res


def examples_from_drafts(drafts: Iterable[Any]) -> List[Dict[str, Any]]:
    """Approved RuleDraft rows -> training examples. Anything not APPROVED is ignored."""
    out = []
    for d in drafts:
        if getattr(d, "status", None) != "APPROVED" or not getattr(d, "rase_spec", None):
            continue
        out.append({"id": str(getattr(d, "id", "")), "text": d.source_text, "rase": d.rase_spec,
                    "original": getattr(d, "original_rase", None)})
    return out


def correction_stats(examples: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """How much the expert had to change: share of approved rules edited, mean similarity before/after."""
    from app.rase_extraction.metrics import structural_similarity

    with_orig = [e for e in examples if e.get("original")]
    if not with_orig:
        return {"approved": len(examples), "compared": 0, "edited": 0, "edited_share": None, "mean_similarity_to_final": None}
    sims = [structural_similarity(e["original"], e["rase"])["similarity"] for e in with_orig]
    edited = sum(1 for s in sims if s < 0.9999)
    return {"approved": len(examples), "compared": len(with_orig), "edited": edited,
            "edited_share": round(edited / len(with_orig), 4), "mean_similarity_to_final": round(sum(sims) / len(sims), 4)}


def finetune_jsonl_rows(examples: Sequence[Dict[str, Any]], system_prompt: str) -> List[Dict[str, Any]]:
    """Approved pairs in the chat fine-tuning format of the base paper's Algorithm 2 (for open models later)."""
    import json

    return [{"messages": [{"role": "system", "content": system_prompt},
                          {"role": "user", "content": f"<clause>{e['text']}</clause>"},
                          {"role": "assistant", "content": json.dumps(e["rase"], ensure_ascii=False)}]}
            for e in examples]


def mean(values: Sequence[float]) -> Optional[float]:
    vals = [v for v in values if v is not None and not math.isnan(v)]
    return round(sum(vals) / len(vals), 4) if vals else None
