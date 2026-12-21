"""Confidence intervals for the small samples this project reports.

* Wilson score interval for proportions (agreement, false PASS rate, abstention rate). It behaves well at 0 % and
  100 %, which is exactly where our safety numbers sit; a normal approximation would give a zero-width interval.
* Percentile bootstrap for statistics that are not simple proportions (clause F1, Cohen's kappa), resampling whole
  items with a fixed seed so every run prints the same interval.

An interval is reported only when the sample has at least ``MIN_N`` items; below that we print the raw count.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable, Dict, List, Optional, Sequence

Z95 = 1.959963984540054
MIN_N = 10
BOOTSTRAP_SAMPLES = 2000
BOOTSTRAP_SEED = 7


def wilson(successes: int, n: int, z: float = Z95) -> Optional[Dict[str, float]]:
    if n <= 0:
        return None
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"estimate": round(p, 4), "low": round(max(0.0, centre - half), 4), "high": round(min(1.0, centre + half), 4),
            "successes": successes, "n": n, "method": "Wilson 95%"}


def bootstrap(items: Sequence[Any], statistic: Callable[[Sequence[Any]], Optional[float]],
              samples: int = BOOTSTRAP_SAMPLES, seed: int = BOOTSTRAP_SEED) -> Optional[Dict[str, Any]]:
    n = len(items)
    if n < MIN_N:
        return None
    est = statistic(items)
    if est is None:
        return None
    rng = random.Random(seed)
    vals: List[float] = []
    for _ in range(samples):
        v = statistic([items[rng.randrange(n)] for _ in range(n)])
        if v is not None and not math.isnan(v):
            vals.append(v)
    if len(vals) < samples * 0.9:
        return None
    vals.sort()
    lo, hi = vals[int(0.025 * (len(vals) - 1))], vals[int(0.975 * (len(vals) - 1))]
    return {"estimate": round(est, 4), "low": round(lo, 4), "high": round(hi, 4), "n": n,
            "method": f"percentile bootstrap, {samples} resamples, seed {seed}"}


def decision_rates(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Safety-oriented rates with intervals. NEEDS REVIEW and NOT DETECTED are abstentions, kept apart from PASS/FAIL."""
    abst = {"NEEDS REVIEW", "NOT DETECTED"}
    n = len(rows)
    exp_fail = [r for r in rows if r["expected_status"] == "FAIL"]
    exp_pass = [r for r in rows if r["expected_status"] == "PASS"]
    not_pass = [r for r in rows if r["expected_status"] != "PASS"]
    return {
        "agreement": wilson(sum(1 for r in rows if r["expected_status"] == r["predicted_status"]), n),
        "false_pass_rate": wilson(sum(1 for r in exp_fail if r["predicted_status"] == "PASS"), len(exp_fail)),
        "unsafe_pass_rate": wilson(sum(1 for r in not_pass if r["predicted_status"] == "PASS"), len(not_pass)),
        "false_fail_rate": wilson(sum(1 for r in exp_pass if r["predicted_status"] == "FAIL"), len(exp_pass)),
        "abstention_rate": wilson(sum(1 for r in rows if r["predicted_status"] in abst), n),
        "abstention_when_decidable": wilson(
            sum(1 for r in rows if r["expected_status"] in ("PASS", "FAIL") and r["predicted_status"] in abst),
            sum(1 for r in rows if r["expected_status"] in ("PASS", "FAIL"))),
    }


def fmt_ci(ci: Optional[Dict[str, Any]], pct: bool = True) -> str:
    if not ci:
        return "—"
    if pct:
        return f"{100 * ci['estimate']:.1f}% [{100 * ci['low']:.1f}, {100 * ci['high']:.1f}]"
    return f"{ci['estimate']:.3f} [{ci['low']:.3f}, {ci['high']:.3f}]"
