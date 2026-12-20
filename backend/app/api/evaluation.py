"""Machine-learning & system evaluation API.

All metrics are computed from stored ground truth and real predictions (uploaded by
the user, or produced live by this application's parser / rule engine / retriever).
Nothing on these endpoints returns a hard-coded score.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.evaluation import service as S
from app.models.auth import User
from app.models.evaluation import EvaluationDataset, EvaluationDatasetVersion, EvaluationRun

evaluation_router = APIRouter(prefix="/api/evaluation", tags=["ML Evaluation"])

APP_VERSION = "2.0.0"
MAX_RECORDS = 50_000


def _code_fingerprint(*modules: str) -> str:
    h = hashlib.sha256()
    for m in modules:
        p = Path(__file__).resolve().parents[1] / m
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:10]


LIVE_SYSTEMS = {
    "cad_extraction": ("RERA Auditor DXF parser", ["cad/dxf_parser.py"], {"cad_extraction"}),
    "compliance_engine": ("RERA Auditor deterministic rule engine", ["compliance/engine.py", "core/units.py"], {"compliance"}),
    "rag_retrieval": ("RERA Auditor regulatory retriever", ["rag/rag_service.py", "rag/embeddings.py"], {"retrieval"}),
    "rase_heuristic": ("Rule-based RASE extractor (baseline)", ["rase_extraction/heuristic.py"], {"rase_extraction"}),
    "rase_llm": ("LLM RASE extractor", ["rase_extraction/llm.py"], {"rase_extraction"}),
    "llm_judge": ("LLM-only compliance judge (baseline)", ["rase_extraction/llm.py"], {"compliance"}),
}


# ------------------------------------------------------------------ helpers


def _owned_dataset(db: Session, dataset_id: uuid.UUID, user: User) -> EvaluationDataset:
    ds = db.get(EvaluationDataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if ds.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You do not have access to this dataset.")
    return ds


def _owned_version(db: Session, version_id: uuid.UUID, user: User) -> EvaluationDatasetVersion:
    v = db.get(EvaluationDatasetVersion, version_id)
    if v is None:
        raise HTTPException(status_code=404, detail="Dataset version not found.")
    _owned_dataset(db, v.dataset_id, user)
    return v


def _owned_run(db: Session, run_id: uuid.UUID, user: User) -> EvaluationRun:
    r = db.get(EvaluationRun, run_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    if r.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You do not have access to this evaluation run.")
    return r


async def _read_upload(file: UploadFile) -> List[Dict[str, Any]]:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(raw) > get_settings().max_upload_bytes:
        raise HTTPException(status_code=413, detail="The uploaded file is larger than the allowed upload size.")
    if Path(file.filename or "").suffix.lower() not in {".csv", ".json"}:
        raise HTTPException(status_code=400, detail="Upload a .csv or .json file.")
    try:
        records, _ = S.parse_records(raw, file.filename or "")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not records:
        raise HTTPException(status_code=400, detail="The file contains no records.")
    if len(records) > MAX_RECORDS:
        raise HTTPException(status_code=413, detail=f"At most {MAX_RECORDS} records per dataset version.")
    return records


def _new_version(db: Session, ds: EvaluationDataset, records: List[Dict[str, Any]], *, ground_truth_source: Optional[str],
                 annotation_info: Optional[str], change_note: Optional[str]) -> EvaluationDatasetVersion:
    last = max((v.version_number for v in ds.versions), default=0)
    report = S.quality_report(ds.task_type, records)
    v = EvaluationDatasetVersion(
        dataset_id=ds.id, version_number=last + 1, records=records, record_count=len(records),
        split_counts=report["split_counts"], ground_truth_source=ground_truth_source, annotation_info=annotation_info,
        quality_report=report, checksum_sha256=S.checksum(records), change_note=change_note,
    )
    db.add(v)
    db.flush()
    return v


def _version_dict(v: EvaluationDatasetVersion, include_sample: bool = False) -> Dict[str, Any]:
    d = {
        "id": str(v.id), "version_number": v.version_number, "record_count": v.record_count,
        "split_counts": v.split_counts, "ground_truth_source": v.ground_truth_source,
        "annotation_info": v.annotation_info, "quality_report": v.quality_report,
        "checksum_sha256": v.checksum_sha256, "change_note": v.change_note, "created_at": v.created_at.isoformat(),
        "label_verification_status": v.label_verification_status, "label_verified_by": v.label_verified_by,
        "label_verified_at": v.label_verified_at.isoformat() if v.label_verified_at else None,
    }
    if include_sample:
        d["sample_records"] = v.records[:20]
    return d


def _dataset_dict(db: Session, ds: EvaluationDataset, detail: bool = False) -> Dict[str, Any]:
    versions = sorted(ds.versions, key=lambda v: v.version_number)
    latest = versions[-1] if versions else None
    run_count = 0
    if versions:
        run_count = len(db.scalars(select(EvaluationRun.id).where(EvaluationRun.dataset_version_id.in_([v.id for v in versions]))).all())
    return {
        "id": str(ds.id), "name": ds.name, "description": ds.description, "task_type": ds.task_type,
        "data_source": ds.data_source, "licence": ds.licence, "is_synthetic": ds.is_synthetic,
        "created_at": ds.created_at.isoformat(), "version_count": len(versions), "run_count": run_count,
        "latest_version": _version_dict(latest, include_sample=detail) if latest else None,
        "versions": [_version_dict(v) for v in versions] if detail else None,
        "live_evaluators": [k for k, (_, _, tasks) in LIVE_SYSTEMS.items() if ds.task_type in tasks],
        "provenance": _provenance(ds, latest),
    }


def _provenance(ds: EvaluationDataset, v: Optional[EvaluationDatasetVersion]) -> Dict[str, Any]:
    missing = [label for label, val in (("data source", ds.data_source), ("licence", ds.licence),
                                         ("ground-truth source", v.ground_truth_source if v else None),
                                         ("labelling method", v.annotation_info if v else None)) if not (val or "").strip()]
    return {"complete": not missing, "missing": missing,
            "kind": "synthetic" if ds.is_synthetic else "real",
            "label_verification_status": v.label_verification_status if v else None}


def _run_dict(db: Session, r: EvaluationRun, full: bool = True) -> Dict[str, Any]:
    v = db.get(EvaluationDatasetVersion, r.dataset_version_id)
    ds = db.get(EvaluationDataset, v.dataset_id) if v else None
    d = {
        "id": str(r.id), "task_type": r.task_type, "system_name": r.system_name, "system_version": r.system_version,
        "prediction_source": r.prediction_source, "split": r.split, "jurisdiction": r.jurisdiction,
        "sample_count": r.sample_count, "duration_ms": round(r.duration_ms, 2), "status": r.status, "error": r.error,
        "is_held_out_test": r.is_held_out_test,
        "created_at": r.created_at.isoformat(), "config": r.config,
        "dataset": {"id": str(ds.id), "name": ds.name, "is_synthetic": ds.is_synthetic, "task_type": ds.task_type} if ds else None,
        "dataset_version": {"id": str(v.id), "version_number": v.version_number, "checksum_sha256": v.checksum_sha256,
                            "ground_truth_source": v.ground_truth_source} if v else None,
        "headline": _headline(r.result),
    }
    if full:
        d["result"] = r.result
        d["predictions_preview"] = (r.predictions or [])[:50]
    return d


_HEADLINE_KEYS = ["clause_f1", "structural_similarity", "accuracy", "macro_f1", "f1", "roc_auc", "mae", "rmse", "r2", "mean_iou", "map_50", "recall_at_5",
                  "mrr", "map", "overall_agreement", "false_pass", "parameter_extraction_rate", "room_mean_iou",
                  "room_type_macro_f1"]


def _headline(result: Dict[str, Any]) -> Dict[str, Any]:
    m = (result or {}).get("metrics") or {}
    out = {k: m[k] for k in _HEADLINE_KEYS if k in m}
    if "automated" in m:
        out.update({f"auto_{k}": v for k, v in m["automated"].items()})
    return out


def _filter_records(records: List[Dict[str, Any]], split: Optional[str], jurisdiction: Optional[str]) -> List[Dict[str, Any]]:
    out = records
    if split:
        out = [r for r in out if str(r.get("split") or "") == split]
    if jurisdiction:
        out = [r for r in out if str(r.get("jurisdiction") or "") == jurisdiction]
    return out


# ------------------------------------------------------------------ catalogue


@evaluation_router.get("/tasks")
def list_tasks(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {
        "tasks": S.TASK_DEFINITIONS,
        "metric_definitions": S.METRIC_DEFINITIONS,
        "live_evaluators": S.LIVE_EVALUATORS,
        "notice": ("Compliance-engine numbers describe agreement with a reference decision. They are not machine-learning "
                   "model accuracy. Metrics that cannot be computed are shown as 'Not enough data'."),
    }


# ------------------------------------------------------------------ datasets


@evaluation_router.get("/datasets")
def list_datasets(
    task_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = select(EvaluationDataset).where(EvaluationDataset.owner_id == current_user.id)
    if task_type:
        stmt = stmt.where(EvaluationDataset.task_type == task_type)
    return [_dataset_dict(db, d) for d in db.scalars(stmt.order_by(desc(EvaluationDataset.created_at))).all()]


@evaluation_router.post("/datasets", status_code=201)
async def create_dataset(
    file: UploadFile = File(...),
    name: str = Form(..., min_length=2, max_length=200),
    task_type: str = Form(...),
    description: Optional[str] = Form(default=None),
    data_source: Optional[str] = Form(default=None),
    licence: Optional[str] = Form(default=None),
    is_synthetic: bool = Form(default=False),
    ground_truth_source: Optional[str] = Form(default=None),
    annotation_info: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if task_type not in S.TASK_TYPES:
        raise HTTPException(status_code=422, detail=f"task_type must be one of {S.TASK_TYPES}.")
    records = await _read_upload(file)
    ds = EvaluationDataset(owner_id=current_user.id, name=name.strip(), task_type=task_type, description=description,
                           data_source=data_source, licence=licence, is_synthetic=is_synthetic)
    db.add(ds)
    db.flush()
    _new_version(db, ds, records, ground_truth_source=ground_truth_source, annotation_info=annotation_info,
                 change_note="Initial upload")
    db.commit()
    db.refresh(ds)
    return _dataset_dict(db, ds, detail=True)


@evaluation_router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    return _dataset_dict(db, _owned_dataset(db, dataset_id, current_user), detail=True)


@evaluation_router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    ds = _owned_dataset(db, dataset_id, current_user)
    db.delete(ds)
    db.commit()
    return Response(status_code=204)


@evaluation_router.post("/datasets/{dataset_id}/versions", status_code=201)
async def add_dataset_version(
    dataset_id: uuid.UUID,
    file: UploadFile = File(...),
    change_note: Optional[str] = Form(default=None),
    ground_truth_source: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ds = _owned_dataset(db, dataset_id, current_user)
    records = await _read_upload(file)
    v = _new_version(db, ds, records, ground_truth_source=ground_truth_source, annotation_info=None, change_note=change_note)
    db.commit()
    return _version_dict(v, include_sample=True)


class SplitRequest(BaseModel):
    train: float = Field(default=0.7, ge=0, le=1)
    validation: float = Field(default=0.15, ge=0, le=1)
    test: float = Field(default=0.15, ge=0, le=1)
    seed: int = 42
    stratify_by: Optional[str] = Field(default=None, max_length=60)
    # "auto": keep records of one drawing / project together; None: split row by row
    group_by: Optional[str] = Field(default="auto", max_length=60)


@evaluation_router.post("/datasets/{dataset_id}/versions/{version_id}/split", status_code=201)
def split_dataset_version(
    dataset_id: uuid.UUID, version_id: uuid.UUID, payload: SplitRequest,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Create a NEW version with train/validation/test assignments (the source version is never modified)."""
    ds = _owned_dataset(db, dataset_id, current_user)
    v = _owned_version(db, version_id, current_user)
    if v.dataset_id != ds.id:
        raise HTTPException(status_code=400, detail="Version does not belong to this dataset.")
    try:
        records = S.assign_splits(v.records, train=payload.train, validation=payload.validation, test=payload.test,
                                  seed=payload.seed, stratify_by=payload.stratify_by, group_by=payload.group_by)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    nv = _new_version(db, ds, records, ground_truth_source=v.ground_truth_source, annotation_info=v.annotation_info,
                      change_note=f"Split of v{v.version_number}: {payload.model_dump()}")
    db.commit()
    return _version_dict(nv, include_sample=True)


@evaluation_router.post("/samples/install")
def install_sample_datasets(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Install the bundled, clearly-labelled SYNTHETIC datasets for this user (idempotent by name)."""
    created, skipped = [], []
    for fname, task in S.SAMPLE_FILES:
        records, meta = S.load_sample(fname)
        name = f"[Synthetic] {meta.get('name') or Path(fname).stem}"
        exists = db.scalar(select(EvaluationDataset).where(EvaluationDataset.owner_id == current_user.id, EvaluationDataset.name == name))
        if exists:
            skipped.append(name)
            continue
        ds = EvaluationDataset(owner_id=current_user.id, name=name, task_type=task, is_synthetic=True,
                               description=meta.get("notice") or S_SYNTHETIC_FALLBACK,
                               data_source="Bundled with RERA Auditor AI (scripts/generate_evaluation_benchmarks.py)",
                               licence=meta.get("licence") or "CC0-1.0 (synthetic)")
        db.add(ds)
        db.flush()
        _new_version(db, ds, records, ground_truth_source=meta.get("ground_truth_source") or "Synthetic generator",
                     annotation_info="Synthetic; not expert-reviewed", change_note="Bundled sample")
        created.append(name)
    db.commit()
    return {"created": created, "skipped": skipped}


S_SYNTHETIC_FALLBACK = "Synthetic sample dataset bundled for demonstration. Not real project data."


# ------------------------------------------------------------------ runs


@evaluation_router.post("/runs", status_code=201)
async def run_uploaded_evaluation(
    dataset_version_id: uuid.UUID = Form(...),
    system_name: str = Form(..., min_length=1, max_length=160),
    system_version: str = Form(..., min_length=1, max_length=80),
    split: Optional[str] = Form(default=None),
    jurisdiction: Optional[str] = Form(default=None),
    config_json: Optional[str] = Form(default=None),
    predictions: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Evaluate predictions that the user supplies (in a separate file, or embedded in the dataset)."""
    v = _owned_version(db, dataset_version_id, current_user)
    ds = db.get(EvaluationDataset, v.dataset_id)
    if ds.task_type == "cad_extraction":
        raise HTTPException(status_code=422, detail="CAD benchmark datasets are evaluated with the live 'cad_extraction' evaluator.")
    try:
        config = json.loads(config_json) if config_json else {}
        if not isinstance(config, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=422, detail="config_json must be a JSON object.")
    records = _filter_records(v.records, split, jurisdiction)
    merge_warn: List[str] = []
    source = "embedded_in_dataset"
    if predictions is not None and predictions.filename:
        preds = await _read_upload(predictions)
        records, merge_warn = S.merge_predictions(ds.task_type, records, preds)
        source = "uploaded"
    if not records:
        raise HTTPException(status_code=422, detail="No records match the selected split / jurisdiction.")
    t0 = time.perf_counter()
    try:
        result = S.compute_uploaded(ds.task_type, records, config)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not compute metrics: {exc}") from exc
    result["warnings"] = merge_warn + _honesty_warnings(ds, v, records) + result.get("warnings", [])
    run = EvaluationRun(is_held_out_test=S.is_held_out_test(records),
        owner_id=current_user.id, dataset_version_id=v.id, task_type=ds.task_type, system_name=system_name.strip(),
        system_version=system_version.strip(), prediction_source=source, split=split, jurisdiction=jurisdiction,
        config=config, sample_count=int(result.get("sample_count", 0)), result=result,
        predictions=[], duration_ms=(time.perf_counter() - t0) * 1000.0,
    )
    db.add(run)
    db.commit()
    return _run_dict(db, run)


def _honesty_warnings(ds: EvaluationDataset, v: EvaluationDatasetVersion, records: List[Dict[str, Any]]) -> List[str]:
    """Warnings that travel with every run so results are not over-claimed."""
    w: List[str] = []
    if not S.is_held_out_test(records):
        counts = dict(Counter(str(r.get("split") or "unassigned") for r in records))
        w.append(f"Not a held-out test result: the scored records come from {counts}. Report final results only on the 'test' split.")
    if ds.is_synthetic:
        w.append("Synthetic dataset: these numbers do not describe performance on real drawings or real projects.")
    if v.label_verification_status != "EXPERT_VERIFIED":
        w.append(f"Ground-truth labels are {v.label_verification_status.replace('_', ' ').lower()} (not expert-verified).")
    if (v.quality_report or {}).get("group_leakage"):
        w.append("This dataset version has drawings or projects in both training and test splits (data leakage).")
    return w


class LabelVerificationRequest(BaseModel):
    status: str = Field(pattern="^(UNVERIFIED|PARTIALLY_VERIFIED|EXPERT_VERIFIED)$")
    verified_by: str = Field(min_length=2, max_length=200)
    method: Optional[str] = Field(default=None, max_length=2000)


@evaluation_router.post("/datasets/{dataset_id}/versions/{version_id}/label-verification")
def set_label_verification(dataset_id: uuid.UUID, version_id: uuid.UUID, payload: LabelVerificationRequest,
                           current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Record who checked the ground-truth labels of a version and how. The records themselves are not changed."""
    ds = _owned_dataset(db, dataset_id, current_user)
    v = _owned_version(db, version_id, current_user)
    if v.dataset_id != ds.id:
        raise HTTPException(status_code=400, detail="Version does not belong to this dataset.")
    v.label_verification_status = payload.status
    v.label_verified_by = payload.verified_by.strip()
    v.label_verified_at = datetime.now(timezone.utc)
    if payload.method:
        v.annotation_info = ((v.annotation_info or "") + f"\nLabel verification: {payload.method.strip()}").strip()
    db.commit()
    return _version_dict(v)


class LiveRunRequest(BaseModel):
    dataset_version_id: uuid.UUID
    evaluator: str = Field(pattern="^(cad_extraction|compliance_engine|rag_retrieval|rase_heuristic|rase_llm|llm_judge)$")
    split: Optional[str] = None
    jurisdiction: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)


@evaluation_router.post("/runs/live", status_code=201)
def run_live_evaluation(payload: LiveRunRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Generate predictions NOW with this application's own components, then score them."""
    v = _owned_version(db, payload.dataset_version_id, current_user)
    ds = db.get(EvaluationDataset, v.dataset_id)
    sys_name, modules, tasks = LIVE_SYSTEMS[payload.evaluator]
    if ds.task_type not in tasks:
        raise HTTPException(status_code=422, detail=f"The '{payload.evaluator}' evaluator works with {sorted(tasks)} datasets, not '{ds.task_type}'.")
    records = _filter_records(v.records, payload.split, payload.jurisdiction)
    if not records:
        raise HTTPException(status_code=422, detail="No records match the selected split / jurisdiction.")
    t0 = time.perf_counter()
    if payload.evaluator == "cad_extraction":
        result, preds = S.live_cad_extraction(records, payload.config)
    elif payload.evaluator == "compliance_engine":
        result, preds = S.live_compliance(db, records, payload.config)
    elif payload.evaluator == "rag_retrieval":
        result, preds = S.live_rag(db, records, payload.config)
    else:
        try:
            if payload.evaluator == "llm_judge":
                result, preds = S.live_llm_judge(db, records, payload.config)
            else:
                result, preds = S.live_rase(records, payload.config, use_llm=payload.evaluator == "rase_llm")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    duration = (time.perf_counter() - t0) * 1000.0
    result["warnings"] = _honesty_warnings(ds, v, records) + list(result.get("warnings") or [])
    run = EvaluationRun(is_held_out_test=S.is_held_out_test(records),
        owner_id=current_user.id, dataset_version_id=v.id, task_type=ds.task_type, system_name=sys_name,
        system_version=f"app {APP_VERSION} / code {_code_fingerprint(*modules)}",
        prediction_source=f"live:{payload.evaluator}", split=payload.split, jurisdiction=payload.jurisdiction,
        config=payload.config, sample_count=int(result.get("sample_count", 0)), result=result,
        predictions=preds[:2000], duration_ms=duration,
    )
    db.add(run)
    db.commit()
    return _run_dict(db, run)


@evaluation_router.get("/runs")
def list_runs(
    task_type: Optional[str] = None,
    dataset_id: Optional[uuid.UUID] = None,
    system_name: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    stmt = select(EvaluationRun).where(EvaluationRun.owner_id == current_user.id)
    if task_type:
        stmt = stmt.where(EvaluationRun.task_type == task_type)
    if system_name:
        stmt = stmt.where(EvaluationRun.system_name == system_name)
    if jurisdiction:
        stmt = stmt.where(EvaluationRun.jurisdiction == jurisdiction)
    if dataset_id:
        vids = db.scalars(select(EvaluationDatasetVersion.id).where(EvaluationDatasetVersion.dataset_id == dataset_id)).all()
        stmt = stmt.where(EvaluationRun.dataset_version_id.in_(vids))
    return [_run_dict(db, r, full=False) for r in db.scalars(stmt.order_by(desc(EvaluationRun.created_at)).limit(200)).all()]


@evaluation_router.get("/runs/{run_id}")
def get_run(run_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, Any]:
    return _run_dict(db, _owned_run(db, run_id, current_user))


@evaluation_router.delete("/runs/{run_id}", status_code=204)
def delete_run(run_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    r = _owned_run(db, run_id, current_user)
    db.delete(r)
    db.commit()
    return Response(status_code=204)


@evaluation_router.get("/compare")
def compare_runs(
    run_ids: str = Query(..., description="Comma-separated run ids (2-6)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        ids = [uuid.UUID(x.strip()) for x in run_ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(status_code=422, detail="run_ids must be UUIDs.")
    if not 2 <= len(ids) <= 6:
        raise HTTPException(status_code=422, detail="Compare between 2 and 6 runs.")
    runs = [_owned_run(db, i, current_user) for i in ids]
    tasks = {r.task_type for r in runs}
    keys: List[str] = []
    for r in runs:
        for k, val in ((r.result or {}).get("metrics") or {}).items():
            if isinstance(val, (int, float)) and k not in keys:
                keys.append(k)
    rows = [{"metric": k, "definition": S.METRIC_DEFINITIONS.get(k),
             "values": {str(r.id): ((r.result or {}).get("metrics") or {}).get(k) for r in runs}} for k in keys]
    datasets = {r.dataset_version_id for r in runs}
    notes = []
    if len(tasks) > 1:
        notes.append("These runs are for different task types; their metrics are not directly comparable.")
    if len(datasets) > 1:
        notes.append("These runs used different dataset versions; differences may come from the data, not the system.")
    return {"runs": [_run_dict(db, r, full=False) for r in runs], "rows": rows, "notes": notes}


# ------------------------------------------------------------------ export


def _flatten(prefix: str, obj: Any, out: List[List[Any]]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flatten(f"{prefix}.{k}" if prefix else str(k), v, out)
    elif isinstance(obj, list):
        if len(obj) <= 50 and all(not isinstance(x, (dict, list)) for x in obj):
            out.append([prefix, json.dumps(obj)])
        elif prefix.endswith("matrix"):
            out.append([prefix, json.dumps(obj)])
    else:
        out.append([prefix, "Not enough data" if obj is None else obj])


@evaluation_router.get("/runs/{run_id}/export")
def export_run(
    run_id: uuid.UUID,
    format: str = Query(default="json", pattern="^(json|csv|pdf)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    r = _owned_run(db, run_id, current_user)
    data = _run_dict(db, r)
    data["predictions"] = r.predictions
    fname = f"evaluation_{r.task_type}_{str(r.id)[:8]}"
    if format == "json":
        return Response(json.dumps(data, indent=2, default=str), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{fname}.json"'})
    if format == "csv":
        rows: List[List[Any]] = []
        for k in ("system_name", "system_version", "prediction_source", "task_type", "sample_count", "split", "is_held_out_test", "created_at"):
            rows.append([k, data[k]])
        if data.get("dataset"):
            rows.append(["dataset.name", data["dataset"]["name"]])
            rows.append(["dataset.is_synthetic", data["dataset"]["is_synthetic"]])
        if data.get("dataset_version"):
            rows.append(["dataset_version.number", data["dataset_version"]["version_number"]])
            rows.append(["dataset_version.checksum_sha256", data["dataset_version"]["checksum_sha256"]])
        _flatten("result", {k: v for k, v in r.result.items() if k not in {"curves", "per_item"}}, rows)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["field", "value"])
        w.writerows(rows)
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{fname}.csv"'})
    pdf = _render_pdf(data)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})


def _render_pdf(data: Dict[str, Any]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="RERA Auditor AI - Evaluation Report")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=17, textColor=colors.black)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=colors.black, spaceBefore=8)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=9, leading=12, textColor=colors.HexColor("#191919"))
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#555555"))

    def esc(x: Any) -> str:
        return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def tbl(rows: List[List[Any]], widths=None) -> Table:
        t = Table([[Paragraph(esc(c), body) for c in row] for row in rows], colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.black), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BDBDBD")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F2F2")]),
        ]))
        return t

    res = data["result"]
    story: List[Any] = [Paragraph("RERA AUDITOR AI — Evaluation Report", h1)]
    ds = data.get("dataset") or {}
    dv = data.get("dataset_version") or {}
    story.append(tbl([
        ["Field", "Value"],
        ["Task", data["task_type"]],
        ["System", f"{data['system_name']} ({data['system_version']})"],
        ["Predictions", data["prediction_source"]],
        ["Dataset", f"{ds.get('name')} v{dv.get('version_number')}" + ("  [SYNTHETIC]" if ds.get("is_synthetic") else "")],
        ["Ground truth source", dv.get("ground_truth_source") or "not stated"],
        ["Held-out test result", "Yes (all records from the test split)" if data.get("is_held_out_test") else
         f"No (split: {data.get('split') or 'all records'}). Not a final test result."],
        ["Dataset checksum (SHA-256)", dv.get("checksum_sha256")],
        ["Samples", data["sample_count"]],
        ["Evaluated (UTC)", data["created_at"]],
    ], widths=[55 * mm, 119 * mm]))

    def metric_rows(m: Dict[str, Any]) -> List[List[Any]]:
        rows = [["Metric", "Value", "Meaning"]]
        for k, val in m.items():
            if isinstance(val, dict):
                for k2, v2 in val.items():
                    rows.append([f"{k}.{k2}", "Not enough data" if v2 is None else (json.dumps(v2) if isinstance(v2, dict) else v2), S.METRIC_DEFINITIONS.get(k2, "")])
            else:
                rows.append([k, "Not enough data" if val is None else val, S.METRIC_DEFINITIONS.get(k, "")])
        return rows

    story += [Paragraph("Metric summary", h2), tbl(metric_rows(res.get("metrics") or {}), widths=[48 * mm, 30 * mm, 96 * mm])]
    for name, sec in (res.get("sections") or {}).items():
        if sec:
            story += [Paragraph(f"Section: {name.replace('_', ' ')}", h2), tbl(metric_rows(sec.get("metrics") or {}), widths=[48 * mm, 30 * mm, 96 * mm])]
    cm = res.get("confusion_matrix")
    if cm and cm.get("labels"):
        story += [Paragraph("Confusion matrix (rows = actual / expected, columns = predicted)", h2),
                  tbl([[""] + cm["labels"]] + [[lab] + row for lab, row in zip(cm["labels"], cm["matrix"])])]
    story += [Paragraph("Configuration", h2), Paragraph(esc(json.dumps(res.get("config") or {}, default=str)), small)]
    if res.get("warnings"):
        story += [Paragraph("Limitations and warnings", h2)] + [Paragraph("• " + esc(w), body) for w in res["warnings"]]
    story += [Spacer(1, 8), Paragraph(
        "All values were computed from the stored dataset version and the recorded predictions. Values shown as "
        "'Not enough data' could not be computed honestly from the available labels. Compliance-engine agreement is "
        "not machine-learning model accuracy." + (" This evaluation used SYNTHETIC data." if ds.get("is_synthetic") else ""), small)]
    doc.build(story)
    return buf.getvalue()
