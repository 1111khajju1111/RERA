"""Unit tests: evaluation metrics are cross-checked against scikit-learn and hand calculations."""

from __future__ import annotations

import math

import numpy as np
import pytest
from sklearn import metrics as skm

from app.evaluation import metrics as M


def test_binary_classification_matches_sklearn():
    rng = np.random.default_rng(7)
    y = rng.integers(0, 2, 200)
    score = np.clip(y * 0.35 + rng.normal(0.35, 0.2, 200), 0, 1)
    pred = (score >= 0.5).astype(int)
    r = M.classification_metrics(y.tolist(), pred.tolist(), positive_label=1, scores=score.tolist())
    m = r["metrics"]
    assert m["accuracy"] == pytest.approx(skm.accuracy_score(y, pred), abs=1e-6)
    assert m["precision"] == pytest.approx(skm.precision_score(y, pred), abs=1e-6)
    assert m["recall"] == pytest.approx(skm.recall_score(y, pred), abs=1e-6)
    assert m["f1"] == pytest.approx(skm.f1_score(y, pred), abs=1e-6)
    assert m["balanced_accuracy"] == pytest.approx(skm.balanced_accuracy_score(y, pred), abs=1e-6)
    assert m["macro_f1"] == pytest.approx(skm.f1_score(y, pred, average="macro"), abs=1e-6)
    assert m["micro_f1"] == pytest.approx(skm.f1_score(y, pred, average="micro"), abs=1e-6)
    assert m["weighted_f1"] == pytest.approx(skm.f1_score(y, pred, average="weighted"), abs=1e-6)
    assert m["roc_auc"] == pytest.approx(skm.roc_auc_score(y, score), abs=1e-6)
    assert m["pr_auc"] == pytest.approx(skm.average_precision_score(y, score), abs=1e-6)
    tn, fp, fn, tp = skm.confusion_matrix(y, pred).ravel()
    assert (m["tp"], m["tn"], m["fp"], m["fn"]) == (tp, tn, fp, fn)
    assert m["specificity"] == pytest.approx(tn / (tn + fp), abs=1e-6)
    assert r["curves"]["roc"] and r["curves"]["pr"]


def test_multiclass_matches_sklearn_and_reports_confusion_matrix():
    yt = ["a", "b", "c", "a", "b", "c", "a", "a", "c", "b"]
    yp = ["a", "b", "b", "a", "c", "c", "a", "b", "c", "b"]
    r = M.classification_metrics(yt, yp)
    assert r["metrics"]["macro_f1"] == pytest.approx(skm.f1_score(yt, yp, average="macro"), abs=1e-6)
    assert r["metrics"]["weighted_f1"] == pytest.approx(skm.f1_score(yt, yp, average="weighted"), abs=1e-6)
    assert r["confusion_matrix"]["matrix"] == skm.confusion_matrix(yt, yp, labels=["a", "b", "c"]).tolist()
    assert r["metrics"]["roc_auc"] is None  # no scores -> not fabricated
    assert any("ROC-AUC" in w for w in r["warnings"])


def test_zero_division_returns_none_not_zero():
    r = M.classification_metrics([0, 0, 0], [0, 0, 0], positive_label=0)
    assert r["metrics"]["accuracy"] == 1.0
    assert r["per_class"]["0"]["specificity"] is None  # no negatives exist
    r2 = M.classification_metrics([1, 0], [0, 0], positive_label=1)
    assert r2["metrics"]["precision"] is None  # never predicted positive
    assert r2["metrics"]["recall"] == 0.0


def test_auc_undefined_with_single_class():
    r = M.classification_metrics([1, 1, 1], [1, 0, 1], positive_label=1, scores=[0.9, 0.2, 0.8])
    assert r["metrics"]["roc_auc"] is None


def test_regression_metrics_and_units():
    yt = [10.0, 20.0, 30.0, 0.0]
    yp = [11.0, 18.0, 33.0, 1.0]
    r = M.regression_metrics(yt, yp)
    assert r["metrics"]["mae"] == pytest.approx(skm.mean_absolute_error(yt, yp))
    assert r["metrics"]["mse"] == pytest.approx(skm.mean_squared_error(yt, yp))
    assert r["metrics"]["rmse"] == pytest.approx(math.sqrt(skm.mean_squared_error(yt, yp)))
    assert r["metrics"]["r2"] == pytest.approx(skm.r2_score(yt, yp))
    # MAPE excludes the zero ground truth and says so
    assert r["metrics"]["mape"] == pytest.approx(np.mean([0.1, 0.1, 0.1]) * 100)
    assert any("MAPE excludes" in w for w in r["warnings"])
    # units: 1000 mm vs 1 m is zero error
    r2 = M.regression_metrics([1.0, 2.0], [1000.0, 2100.0], true_units=["m", "m"], pred_units=["mm", "mm"], target_unit="m")
    assert r2["metrics"]["mae"] == pytest.approx(0.05)
    r3 = M.regression_metrics([1.0], [1.0], true_units=["m"], pred_units=["sqm"])
    assert r3["sample_count"] == 0 and r3["metrics"]["mae"] is None


def test_regression_r2_undefined_for_constant_truth():
    r = M.regression_metrics([5, 5, 5], [5, 6, 4])
    assert r["metrics"]["r2"] is None


def test_detection_iou_precision_recall_and_map():
    assert M.box_iou([0, 0, 2, 2], [1, 1, 3, 3]) == pytest.approx(1 / 7)
    recs = [
        {"image_id": "a", "ground_truth": [{"label": "door", "bbox": [0, 0, 1, 1]}, {"label": "door", "bbox": [5, 5, 6, 6]}],
         "predictions": [{"label": "door", "bbox": [0, 0, 1, 1], "score": 0.9},
                         {"label": "door", "bbox": [10, 10, 11, 11], "score": 0.8}]},
    ]
    r = M.detection_metrics(recs)
    m = r["metrics"]
    assert (m["tp"], m["fp"], m["fn"]) == (1, 1, 1)
    assert m["precision"] == 0.5 and m["recall"] == 0.5
    # AP: first prediction TP at recall .5 precision 1, second FP -> AP = 0.5
    assert m["map_50"] == pytest.approx(0.5)
    # without scores mAP must not be reported
    for p in recs[0]["predictions"]:
        p.pop("score")
    assert M.detection_metrics(recs)["metrics"]["map_50"] is None


def test_segmentation_iou_and_dice():
    r = M.segmentation_metrics([
        {"id": "1", "gt_polygon": [[0, 0], [2, 0], [2, 2], [0, 2]], "pred_polygon": [[0, 0], [2, 0], [2, 1], [0, 1]]},
        {"id": "2", "gt_polygon": [[0, 0], [1, 0], [1, 1], [0, 1]], "pred_polygon": None},
    ])
    assert r["metrics"]["mean_iou"] == pytest.approx((0.5 + 0.0) / 2)
    assert r["metrics"]["mean_dice"] == pytest.approx((2 * 2 / 6 + 0) / 2)


def test_retrieval_metrics_hand_computed():
    recs = [
        {"query_id": "q1", "relevant_ids": ["a", "b"], "retrieved_ids": ["x", "a", "y", "b"], "latency_ms": 10},
        {"query_id": "q2", "relevant_ids": ["c"], "retrieved_ids": ["c", "z"], "latency_ms": 30, "cited_ids": ["c", "z"]},
    ]
    r = M.retrieval_metrics(recs, ks=(1, 2, 4))
    m = r["metrics"]
    assert m["mrr"] == pytest.approx((0.5 + 1.0) / 2)
    assert m["recall_at_1"] == pytest.approx((0 + 1) / 2)
    assert m["recall_at_4"] == pytest.approx(1.0)
    assert m["precision_at_2"] == pytest.approx((0.5 + 0.5) / 2)
    ap1 = (1 / 2 + 2 / 4) / 2
    assert m["map"] == pytest.approx((ap1 + 1.0) / 2)
    assert m["citation_accuracy"] == pytest.approx(0.5)
    assert m["latency_mean_ms"] == pytest.approx(20)


def test_compliance_decision_metrics_counts_false_pass():
    recs = [
        {"case_id": 1, "rule_code": "R1", "jurisdiction": "MH", "expected_status": "FAIL", "predicted_status": "PASS"},
        {"case_id": 2, "rule_code": "R1", "jurisdiction": "MH", "expected_status": "PASS", "predicted_status": "PASS"},
        {"case_id": 3, "rule_code": "R2", "jurisdiction": "KA", "expected_status": "PASS", "predicted_status": "FAIL"},
        {"case_id": 4, "rule_code": "R2", "jurisdiction": "KA", "expected_status": "NOT DETECTED", "predicted_status": "PASS"},
        {"case_id": 5, "rule_code": "R3", "jurisdiction": "KA", "expected_status": "NOT APPLICABLE", "predicted_status": "FAIL"},
    ]
    r = M.compliance_decision_metrics(recs)
    m = r["metrics"]
    assert m["false_pass"] == 1 and m["false_fail"] == 1 and m["unsafe_pass"] == 2
    assert m["overall_agreement"] == pytest.approx(1 / 5)
    assert m["applicability_errors"] == 1
    assert r["per_class"]["by_jurisdiction"]["KA"]["n"] == 3
    assert any("Missing data must never pass" in w for w in r["warnings"])


def test_llm_answer_separates_automated_and_human():
    r = M.llm_answer_metrics([
        {"id": "1", "question": "front setback requirement", "answer": "The front setback must be 4.5 metres.",
         "evidence": ["Front marginal open space must be at least 4.5 metres for roads 9-12 m."],
         "claims": [{"text": "4.5 m", "supported": True}, {"text": "applies everywhere", "supported": False}],
         "human_scores": {"groundedness": 4}},
    ])
    assert r["metrics"]["automated"]["groundedness_proxy"] is not None
    assert r["metrics"]["human_labelled"]["unsupported_claim_rate"] == 0.5
    assert r["metrics"]["human_review_scores"]["groundedness"]["mean"] == 4.0
    assert r["metrics"]["human_labelled"]["citation_correctness"] is None
