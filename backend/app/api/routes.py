from collections import Counter
import shutil
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.engines.evaluation_engine import compute_evaluation_metrics, evaluate_submission
from app.engines.export_engine import (
    build_benchmark_package_zip,
    build_images_zip,
    serialize_benchmark_csv,
    serialize_benchmark_json,
    serialize_evaluations_json,
)
from app.engines.inference_engine import (
    configure_model,
    execute_single_inference,
    get_provider_adapter,
    list_provider_statuses,
)
from app.engines.scenario_engine import generate_scenarios
from app.engines.validation_engine import run_validation_suite
from app.models.entities import (
    ActivityLogRecord,
    ModelConfigRecord,
    ModelEvaluationRecord,
    ModelResponseRecord,
    ModelRunRecord,
    ReasoningTaskRecord,
    ScenarioRecord,
    ValidationReportRecord,
    VisualEvidenceRecord,
)
from app.schemas.benchmark import (
    AvailableModelSchema,
    DashboardStatsSchema,
    EvaluationListResponse,
    EvaluationResultSchema,
    EvaluationSubmitRequest,
    GenerateScenarioRequest,
    GenerateScenarioResponse,
    HealthResponse,
    InferenceBatchRequest,
    InferenceBatchResultSchema,
    InferenceRunRequest,
    InferenceRunResultSchema,
    ModelConfigSchema,
    ModelConfigureRequest,
    ModelResponseSchema,
    ModelRunSchema,
    ProviderStatusSchema,
    ReasoningTaskSchema,
    ScenarioSchema,
    ScenarioSummarySchema,
    ValidationReportSchema,
)


router = APIRouter()


def _to_summary(scn: ScenarioRecord) -> ScenarioSummarySchema:
    evidences = list(scn.evidences)
    tasks = list(scn.tasks)
    return ScenarioSummarySchema(
        id=scn.id,
        seed=scn.seed,
        domain=scn.domain,
        machine_type=scn.machine_type,
        fault_category=scn.fault_category,
        fault_type=scn.fault_type,
        fault_severity=scn.fault_severity,
        is_healthy=scn.is_healthy,
        difficulty=scn.difficulty,
        validation_status=scn.validation_status,
        dataset_version=getattr(scn, "dataset_version", "1.1.0"),
        split=getattr(scn, "split", "train"),
        evidence_count=len(evidences),
        task_count=len(tasks),
        thumbnail_url=evidences[0].relative_url if evidences else None,
        created_at=scn.created_at,
    )


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    scenario_count = 0
    try:
        db.execute(text("SELECT 1"))
        scenario_count = db.query(ScenarioRecord).count()
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service="The Last Operator API",
        version="1.0.0",
        database_connected=db_ok,
        generated_dir_ready=settings.generated_dir.exists(),
        dataset_dir_ready=settings.dataset_dir.exists(),
        scenario_count=scenario_count,
    )


@router.get("/dashboard/stats", response_model=DashboardStatsSchema, tags=["Dashboard"])
def get_dashboard_stats(db: Session = Depends(get_db)):
    scenarios = db.query(ScenarioRecord).all()
    total_scenarios = len(scenarios)
    validated_scenarios = sum(1 for s in scenarios if s.validation_status == "valid")
    invalid_scenarios = sum(1 for s in scenarios if s.validation_status == "invalid")
    pending_scenarios = sum(1 for s in scenarios if s.validation_status == "pending")
    healthy_count = sum(1 for s in scenarios if s.is_healthy)
    faulty_count = total_scenarios - healthy_count

    total_tasks = db.query(ReasoningTaskRecord).count()
    total_visuals = db.query(VisualEvidenceRecord).count()
    total_evaluations = db.query(ModelEvaluationRecord).count()
    configured_models_count = sum(
        len(p["models_count"] if isinstance(p["models_count"], list) else range(p["models_count"]))
        for p in list_provider_statuses()
        if p["configured"]
    )
    completed_runs_count = (
        db.query(ModelRunRecord)
        .filter(ModelRunRecord.execution_status == "completed")
        .count()
    )

    dataset_health_pct = (
        round((validated_scenarios / total_scenarios) * 100.0, 1) if total_scenarios > 0 else 0.0
    )

    domain_counts = Counter(s.domain for s in scenarios)
    fault_counts = Counter(s.fault_type for s in scenarios)
    difficulty_counts = Counter(s.difficulty for s in scenarios)

    logs = (
        db.query(ActivityLogRecord)
        .order_by(ActivityLogRecord.created_at.desc(), ActivityLogRecord.id.desc())
        .limit(12)
        .all()
    )

    return DashboardStatsSchema(
        total_scenarios=total_scenarios,
        validated_scenarios=validated_scenarios,
        invalid_scenarios=invalid_scenarios,
        pending_scenarios=pending_scenarios,
        total_tasks=total_tasks,
        total_visuals=total_visuals,
        total_evaluations=total_evaluations,
        healthy_count=healthy_count,
        faulty_count=faulty_count,
        configured_models_count=configured_models_count,
        completed_runs_count=completed_runs_count,
        dataset_health_pct=dataset_health_pct,
        domain_distribution=[
            {"name": k.replace("_", " ").title(), "key": k, "count": v}
            for k, v in sorted(domain_counts.items())
        ],
        fault_distribution=[
            {"name": k.replace("_", " ").title(), "key": k, "count": v}
            for k, v in fault_counts.most_common()
        ],
        difficulty_distribution=[
            {"name": lvl.title(), "key": lvl, "count": difficulty_counts.get(lvl, 0)}
            for lvl in ("easy", "medium", "hard")
        ],
        recent_activity=[
            {
                "id": log.id,
                "event_type": log.event_type,
                "message": log.message,
                "details": log.details,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
    )


@router.post("/scenarios/generate", response_model=GenerateScenarioResponse, tags=["Scenarios"])
def api_generate_scenarios(request: GenerateScenarioRequest, db: Session = Depends(get_db)):
    if request.clear_existing:
        db.query(ModelEvaluationRecord).delete()
        db.query(ReasoningTaskRecord).delete()
        db.query(VisualEvidenceRecord).delete()
        db.query(ScenarioRecord).delete()
        db.commit()
        if settings.generated_dir.exists():
            for child in settings.generated_dir.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)

    created = generate_scenarios(db, request)
    valid_count = 0
    invalid_count = 0
    val_summary: Dict[str, Any] = {"auto_validated": request.auto_validate}

    if request.auto_validate and created:
        report = run_validation_suite(db, [s.id for s in created])
        valid_count = report.valid_samples
        invalid_count = report.invalid_samples
        val_summary.update(
            {
                "report_id": report.id,
                "pass_rate_pct": report.summary.get("pass_rate_pct", 0.0),
            }
        )
        for s in created:
            db.refresh(s)

    return GenerateScenarioResponse(
        generated_count=len(created),
        valid_count=valid_count,
        invalid_count=invalid_count,
        seed=request.seed,
        scenarios=[_to_summary(s) for s in created],
        validation_summary=val_summary,
    )


@router.get("/scenarios", response_model=List[ScenarioSummarySchema], tags=["Scenarios"])
def list_scenarios(
    search: Optional[str] = Query(default=None),
    domain: Optional[str] = Query(default=None),
    fault_type: Optional[str] = Query(default=None),
    difficulty: Optional[str] = Query(default=None),
    validation_status: Optional[str] = Query(default=None),
    split: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(ScenarioRecord)
    if domain:
        query = query.filter(ScenarioRecord.domain == domain)
    if fault_type:
        query = query.filter(ScenarioRecord.fault_type == fault_type)
    if difficulty:
        query = query.filter(ScenarioRecord.difficulty == difficulty)
    if validation_status:
        query = query.filter(ScenarioRecord.validation_status == validation_status)
    if split:
        query = query.filter(ScenarioRecord.split == split)

    scenarios = query.order_by(ScenarioRecord.created_at.desc()).all()
    if search:
        q = search.strip().lower()
        scenarios = [
            s
            for s in scenarios
            if q in s.id.lower()
            or q in s.machine_type.lower()
            or q in s.fault_type.lower()
            or q in s.domain.lower()
        ]
    return [_to_summary(s) for s in scenarios]


@router.get("/scenarios/{scenario_id}", response_model=ScenarioSchema, tags=["Scenarios"])
def get_scenario_detail(scenario_id: str, db: Session = Depends(get_db)):
    scn = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return scn


@router.get("/scenarios/{scenario_id}/tasks", response_model=List[ReasoningTaskSchema], tags=["Scenarios"])
def get_scenario_tasks(scenario_id: str, db: Session = Depends(get_db)):
    scn = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return list(scn.tasks)


@router.post("/validation/run", response_model=ValidationReportSchema, tags=["Validation"])
def api_run_validation(db: Session = Depends(get_db)):
    report = run_validation_suite(db)
    return report


@router.get("/validation/report", response_model=Optional[ValidationReportSchema], tags=["Validation"])
def api_get_latest_validation_report(db: Session = Depends(get_db)):
    report = (
        db.query(ValidationReportRecord)
        .order_by(ValidationReportRecord.created_at.desc())
        .first()
    )
    if not report:
        return None
    return report


@router.post("/evaluation/submit", response_model=EvaluationResultSchema, tags=["Evaluation"])
def api_submit_evaluation(payload: EvaluationSubmitRequest, db: Session = Depends(get_db)):
    try:
        record = evaluate_submission(db, payload)
        return record
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/evaluation/results", response_model=EvaluationListResponse, tags=["Evaluation"])
def api_get_evaluation_results(
    model_name: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(ModelEvaluationRecord)
    if model_name:
        query = query.filter(ModelEvaluationRecord.model_name == model_name)
    records = query.order_by(ModelEvaluationRecord.created_at.desc()).all()

    scenarios = db.query(ScenarioRecord.id, ScenarioRecord.is_healthy).all()
    healthy_map = {s.id: s.is_healthy for s in scenarios}
    metrics = compute_evaluation_metrics(records, healthy_map)

    return EvaluationListResponse(metrics=metrics, results=records)


@router.get("/export/json", tags=["Export"])
def api_export_json(
    only_valid: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    payload = serialize_benchmark_json(db, only_valid=only_valid)
    return JSONResponse(
        content=payload,
        headers={
            "Content-Disposition": 'attachment; filename="the_last_operator_benchmark.json"'
        },
    )


@router.get("/export/csv", tags=["Export"])
def api_export_csv(
    only_valid: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    csv_text = serialize_benchmark_csv(db, only_valid=only_valid)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="the_last_operator_benchmark.csv"'
        },
    )


@router.get("/export/package", tags=["Export"])
def api_export_package(
    only_valid: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    zip_bytes = build_benchmark_package_zip(db, only_valid=only_valid)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="the_last_operator_package.zip"'
        },
    )


@router.get("/export/images", tags=["Export"])
def api_export_images(
    only_valid: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    zip_bytes = build_images_zip(db, only_valid=only_valid)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="the_last_operator_images.zip"'
        },
    )


@router.get("/export/evaluations", tags=["Export"])
def api_export_evaluations(db: Session = Depends(get_db)):
    payload = serialize_evaluations_json(db)
    return JSONResponse(
        content=payload,
        headers={
            "Content-Disposition": 'attachment; filename="the_last_operator_evaluations.json"'
        },
    )


@router.get("/models/providers", response_model=List[ProviderStatusSchema], tags=["Model Lab"])
def api_list_providers():
    return list_provider_statuses()


@router.get("/models/available", response_model=List[AvailableModelSchema], tags=["Model Lab"])
def api_list_available_models(provider: Optional[str] = Query(default=None)):
    providers = [provider] if provider else ["gemini"]
    models: List[Dict[str, Any]] = []
    for p in providers:
        try:
            adapter = get_provider_adapter(p)
            models.extend(adapter.list_models())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return models


@router.post("/models/configure", response_model=ModelConfigSchema, tags=["Model Lab"])
def api_configure_model(payload: ModelConfigureRequest, db: Session = Depends(get_db)):
    try:
        return configure_model(db, payload.provider, payload.model_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/inference/run", response_model=InferenceRunResultSchema, tags=["Model Lab"])
def api_run_inference(payload: InferenceRunRequest, db: Session = Depends(get_db)):
    try:
        return execute_single_inference(
            db=db,
            scenario_id=payload.scenario_id,
            task_id=payload.task_id,
            provider=payload.provider,
            model_name=payload.model_name,
            auto_evaluate=payload.auto_evaluate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/inference/batch", response_model=InferenceBatchResultSchema, tags=["Model Lab"])
def api_run_inference_batch(payload: InferenceBatchRequest, db: Session = Depends(get_db)):
    query = db.query(ScenarioRecord).filter(ScenarioRecord.validation_status == "valid")
    if payload.scenario_ids:
        query = query.filter(ScenarioRecord.id.in_(payload.scenario_ids))
    scenarios = query.order_by(ScenarioRecord.created_at.asc()).limit(payload.limit).all()

    results: List[Dict[str, Any]] = []
    completed = 0
    failed = 0
    for scn in scenarios:
        tasks = list(scn.tasks)
        if payload.task_type:
            tasks = [t for t in tasks if t.task_type == payload.task_type]
        if not tasks:
            continue
        res = execute_single_inference(
            db=db,
            scenario_id=scn.id,
            task_id=tasks[0].id,
            provider=payload.provider,
            model_name=payload.model_name,
            auto_evaluate=payload.auto_evaluate,
        )
        if res["run"].execution_status == "completed":
            completed += 1
        else:
            failed += 1
        results.append(res)

    return InferenceBatchResultSchema(
        provider=payload.provider,
        model_name=payload.model_name,
        requested_count=len(results),
        completed_count=completed,
        failed_count=failed,
        results=results,
    )


@router.get("/inference/runs", response_model=List[ModelRunSchema], tags=["Model Lab"])
def api_list_inference_runs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return (
        db.query(ModelRunRecord)
        .order_by(ModelRunRecord.started_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/inference/runs/{run_id}", response_model=ModelRunSchema, tags=["Model Lab"])
def api_get_inference_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(ModelRunRecord).filter(ModelRunRecord.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Inference run '{run_id}' not found.")
    return run


@router.get("/inference/responses/{response_id}", response_model=ModelResponseSchema, tags=["Model Lab"])
def api_get_inference_response(response_id: str, db: Session = Depends(get_db)):
    resp = db.query(ModelResponseRecord).filter(ModelResponseRecord.id == response_id).first()
    if not resp:
        raise HTTPException(status_code=404, detail=f"Model response '{response_id}' not found.")
    return resp
