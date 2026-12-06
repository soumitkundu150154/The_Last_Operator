from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy.orm import Session

from app.config import settings
from app.engines.evaluation_engine import evaluate_submission
from app.models.entities import (
    ActivityLogRecord,
    ModelConfigRecord,
    ModelResponseRecord,
    ModelRunRecord,
    ReasoningTaskRecord,
    ScenarioRecord,
)
from app.providers.base import ImagePayload, ModelAdapter
from app.providers.gemini_adapter import GeminiAdapter
from app.schemas.benchmark import EvaluationSubmitRequest
from app.utils.svg_rasterizer import svg_file_to_png_bytes


def get_provider_adapter(provider: str) -> ModelAdapter:
    if provider == "gemini":
        # Reload live key from settings/env if updated
        return GeminiAdapter(api_key=settings.gemini_api_key)
    raise ValueError(f"Unsupported inference provider '{provider}'. Supported: ['gemini'].")


def list_provider_statuses() -> List[Dict[str, Any]]:
    gemini = get_provider_adapter("gemini")
    return [
        {
            "provider": "gemini",
            "display_name": "Google Gemini API",
            "configured": gemini.is_configured(),
            "configuration_status": "configured" if gemini.is_configured() else "unconfigured",
            "default_model": settings.gemini_default_model,
            "env_var": "GEMINI_API_KEY",
            "models_count": len(gemini.list_models()),
        }
    ]


def configure_model(
    db: Session,
    provider: str,
    model_name: str,
) -> ModelConfigRecord:
    adapter = get_provider_adapter(provider)
    models = {m["model_name"]: m for m in adapter.list_models()}
    if model_name not in models:
        raise ValueError(f"Model '{model_name}' is not available for provider '{provider}'.")

    m_info = models[model_name]
    status = "configured" if adapter.is_configured() else "unconfigured"

    existing = (
        db.query(ModelConfigRecord)
        .filter(
            ModelConfigRecord.provider == provider,
            ModelConfigRecord.model_name == model_name,
        )
        .first()
    )
    if existing:
        existing.configuration_status = status
        existing.model_version = m_info["model_version"]
        db.commit()
        db.refresh(existing)
        return existing

    rec = ModelConfigRecord(
        id=f"MCF-{uuid.uuid4().hex[:8].upper()}",
        provider=provider,
        model_name=model_name,
        model_version=m_info["model_version"],
        input_capabilities=m_info["input_capabilities"],
        configuration_status=status,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def build_anti_leakage_prompt(scenario: ScenarioRecord, task: ReasoningTaskRecord) -> str:
    """
    Construct a strictly leak-free VLM prompt containing ONLY observable
    machine context, visual evidence identifiers, and the reasoning question.
    Never includes ground truth, hidden fault labels, severity, or expected answers.
    """
    ev_list = "\n".join(
        f"- {ev.id}: {ev.title}" for ev in scenario.evidences
    )
    return (
        "You are an industrial maintenance visual inspection analyst.\n"
        f"Machine Type: {scenario.machine_type}\n"
        f"Task Type: {task.task_type}\n"
        f"Available Visual Evidence:\n{ev_list}\n\n"
        f"Question:\n{task.question}\n\n"
        "Instructions:\n"
        "- Rely strictly on the provided visual evidence images.\n"
        "- State clearly whether the machine/instruments are healthy/normal or faulty.\n"
        "- When reporting a fault, name the fault type and severity (none, low, moderate, or critical).\n"
        "- Cite the supporting Visual Evidence IDs explicitly (e.g., SCN-...-EV-...)."
    )


def _load_scenario_image_payloads(scenario: ScenarioRecord) -> List[ImagePayload]:
    payloads: List[ImagePayload] = []
    for ev in scenario.evidences:
        path = Path(ev.file_path)
        if not path.exists():
            fallback = settings.generated_dir / scenario.id / Path(ev.relative_url.lstrip("/")).name
            if fallback.exists():
                path = fallback
            else:
                raise FileNotFoundError(f"Visual evidence file missing for {ev.id}: {ev.file_path}")
        if ev.file_format.lower() == "svg":
            png_bytes = svg_file_to_png_bytes(path)
            mime = "image/png"
        else:
            png_bytes = path.read_bytes()
            mime = "image/png" if ev.file_format.lower() == "png" else "image/jpeg"
        payloads.append(
            ImagePayload(
                evidence_id=ev.id,
                title=ev.title,
                mime_type=mime,
                data_bytes=png_bytes,
            )
        )
    return payloads


def execute_single_inference(
    db: Session,
    scenario_id: str,
    task_id: str,
    provider: str = "gemini",
    model_name: str = "gemini-4-hydrogen",
    auto_evaluate: bool = True,
    adapter_override: Optional[ModelAdapter] = None,
) -> Dict[str, Any]:
    """
    Run VLM inference on one validated (scenario, task), persist ModelRunRecord
    and ModelResponseRecord, and optionally evaluate against deterministic ground truth.
    """
    scenario = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not scenario:
        raise ValueError(f"Scenario '{scenario_id}' not found.")

    task = (
        db.query(ReasoningTaskRecord)
        .filter(
            ReasoningTaskRecord.id == task_id,
            ReasoningTaskRecord.scenario_id == scenario_id,
        )
        .first()
    )
    if not task:
        raise ValueError(f"Task '{task_id}' for scenario '{scenario_id}' not found.")

    adapter = adapter_override or get_provider_adapter(provider)
    model_cfg = configure_model(db, provider, model_name) if adapter_override is None else None

    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    started_at = datetime.now(timezone.utc)
    run = ModelRunRecord(
        id=run_id,
        scenario_id=scenario.id,
        task_id=task.id,
        model_config_id=model_cfg.id if model_cfg else None,
        provider=provider,
        model_name=model_name,
        execution_status="running",
        started_at=started_at,
    )
    db.add(run)
    db.commit()

    prompt = build_anti_leakage_prompt(scenario, task)
    try:
        images = _load_scenario_image_payloads(scenario)
        inf_res = adapter.run_multimodal_inference(
            model_name=model_name,
            prompt=prompt,
            images=images,
        )
        run.execution_status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.latency_ms = inf_res.latency_ms

        resp_id = f"RSP-{uuid.uuid4().hex[:8].upper()}"
        resp_rec = ModelResponseRecord(
            id=resp_id,
            run_id=run_id,
            raw_response=inf_res.raw_text,
            parsed_response_json=inf_res.parsed_json,
            token_usage=inf_res.token_usage,
        )
        db.add(resp_rec)
        db.add(
            ActivityLogRecord(
                event_type="model_inference",
                message=f"Inference completed with {model_name} on {task.id} ({inf_res.latency_ms} ms).",
                details={"run_id": run_id, "provider": provider, "model_name": model_name},
            )
        )
        db.commit()
        db.refresh(run)
        db.refresh(resp_rec)

        eval_rec = None
        if auto_evaluate and inf_res.raw_text:
            eval_rec = evaluate_submission(
                db,
                EvaluationSubmitRequest(
                    model_name=model_name,
                    scenario_id=scenario.id,
                    task_id=task.id,
                    submitted_response=inf_res.raw_text,
                ),
                submission_source="model_inference",
                run_id=run_id,
            )

        return {
            "run": run,
            "response": resp_rec,
            "evaluation": eval_rec,
        }

    except Exception as exc:
        run.execution_status = "failed"
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = str(exc)
        db.add(
            ActivityLogRecord(
                event_type="model_inference_failed",
                message=f"Inference failed ({model_name} on {task.id}): {exc}",
                details={"run_id": run_id, "provider": provider, "model_name": model_name},
            )
        )
        db.commit()
        db.refresh(run)
        return {
            "run": run,
            "response": None,
            "evaluation": None,
        }
