from app.evaluation.stats import bootstrap, decision_rates, wilson


def test_wilson_known_values():
    ci = wilson(0, 32)
    assert ci["estimate"] == 0 and ci["low"] == 0 and 0.10 < ci["high"] < 0.11   # zero failures still has an upper bound
    ci = wilson(88, 96)
    assert ci["low"] < 0.9167 < ci["high"] and round(ci["estimate"], 4) == 0.9167
    assert wilson(0, 0) is None


def test_bootstrap_is_deterministic_and_skips_tiny_samples():
    items = [1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1]
    mean = lambda xs: sum(xs) / len(xs)
    a, b = bootstrap(items, mean), bootstrap(items, mean)
    assert a == b and a["low"] <= a["estimate"] <= a["high"]
    assert bootstrap(items[:5], mean) is None


def test_decision_rates_keep_abstentions_apart():
    rows = [{"expected_status": "FAIL", "predicted_status": "NEEDS REVIEW"},
            {"expected_status": "FAIL", "predicted_status": "FAIL"},
            {"expected_status": "PASS", "predicted_status": "PASS"},
            {"expected_status": "PASS", "predicted_status": "NOT DETECTED"}]
    r = decision_rates(rows)
    assert r["false_pass_rate"]["successes"] == 0 and r["abstention_rate"]["successes"] == 2
    assert r["false_fail_rate"]["successes"] == 0 and r["agreement"]["successes"] == 2
