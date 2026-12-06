import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.config import settings
from app.models.entities import ModelEvaluationRecord, ScenarioRecord


def serialize_benchmark_json(db: Session, only_valid: bool = True) -> Dict[str, Any]:
    query = db.query(ScenarioRecord)
    if only_valid:
        query = query.filter(ScenarioRecord.validation_status == "valid")
    scenarios = query.order_by(ScenarioRecord.created_at.asc()).all()

    items: List[Dict[str, Any]] = []
    for scn in scenarios:
        items.append(
            {
                "id": scn.id,
                "seed": scn.seed,
                "domain": scn.domain,
                "machine_type": scn.machine_type,
                "machine_configuration": scn.machine_configuration,
                "operating_conditions": scn.operating_conditions,
                "fault_category": scn.fault_category,
                "fault_type": scn.fault_type,
                "fault_severity": scn.fault_severity,
                "is_healthy": scn.is_healthy,
                "instrument_readings": scn.instrument_readings,
                "component_metrics": scn.component_metrics,
                "difficulty": scn.difficulty,
                "validation_status": scn.validation_status,
                "dataset_version": getattr(scn, "dataset_version", "1.1.0"),
                "split": getattr(scn, "split", "train"),
                "ground_truth": scn.ground_truth,
                "visual_evidence": [
                    {
                        "id": ev.id,
                        "evidence_type": ev.evidence_type,
                        "title": ev.title,
                        "relative_url": ev.relative_url,
                        "file_format": ev.file_format,
                        "width": ev.width,
                        "height": ev.height,
                        "metadata_snapshot": ev.metadata_snapshot,
                    }
                    for ev in scn.evidences
                ],
                "tasks": [
                    {
                        "id": t.id,
                        "task_type": t.task_type,
                        "difficulty": t.difficulty,
                        "question": t.question,
                        "expected_answer": t.expected_answer,
                        "expected_labels": t.expected_labels,
                        "evidence_references": t.evidence_references,
                        "evaluation_criteria": t.evaluation_criteria,
                        "reasoning_explanation": t.reasoning_explanation,
                    }
                    for t in scn.tasks
                ],
                "created_at": scn.created_at.isoformat() if scn.created_at else None,
            }
        )

    payload = {
        "benchmark": "THE LAST OPERATOR",
        "version": "1.1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "only_validated_samples": only_valid,
        "scenario_count": len(items),
        "task_count": sum(len(s["tasks"]) for s in items),
        "scenarios": items,
    }

    # Persist snapshot to export_dir (dataset/ locally or /var/data/exports on Render)
    settings.export_dir.mkdir(parents=True, exist_ok=True)
    out_file = settings.export_dir / "the_last_operator_benchmark.json"
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def serialize_benchmark_csv(db: Session, only_valid: bool = True) -> str:
    query = db.query(ScenarioRecord)
    if only_valid:
        query = query.filter(ScenarioRecord.validation_status == "valid")
    scenarios = query.order_by(ScenarioRecord.created_at.asc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "scenario_id",
            "seed",
            "domain",
            "machine_type",
            "fault_category",
            "fault_type",
            "fault_severity",
            "is_healthy",
            "difficulty",
            "split",
            "dataset_version",
            "validation_status",
            "pressure_bar",
            "temperature_c",
            "vibration_mm_s",
            "task_id",
            "task_type",
            "question",
            "expected_answer",
            "evidence_references",
            "reasoning_explanation",
        ]
    )

    for scn in scenarios:
        inst = scn.instrument_readings or {}
        for t in scn.tasks:
            writer.writerow(
                [
                    scn.id,
                    scn.seed,
                    scn.domain,
                    scn.machine_type,
                    scn.fault_category,
                    scn.fault_type,
                    scn.fault_severity,
                    scn.is_healthy,
                    scn.difficulty,
                    getattr(scn, "split", "train"),
                    getattr(scn, "dataset_version", "1.1.0"),
                    scn.validation_status,
                    inst.get("pressure_bar"),
                    inst.get("temperature_c"),
                    inst.get("vibration_mm_s"),
                    t.id,
                    t.task_type,
                    t.question,
                    t.expected_answer,
                    ";".join(t.evidence_references or []),
                    t.reasoning_explanation,
                ]
            )

    csv_text = buf.getvalue()
    settings.export_dir.mkdir(parents=True, exist_ok=True)
    out_file = settings.export_dir / "the_last_operator_benchmark.csv"
    out_file.write_text(csv_text, encoding="utf-8")
    return csv_text


def build_benchmark_package_zip(db: Session, only_valid: bool = True) -> bytes:
    """Create a complete ZIP package containing JSON, CSV, and all generated images."""
    json_data = serialize_benchmark_json(db, only_valid=only_valid)
    csv_text = serialize_benchmark_csv(db, only_valid=only_valid)

    mem_zip = io.BytesIO()
    with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("dataset/the_last_operator_benchmark.json", json.dumps(json_data, indent=2))
        zf.writestr("dataset/the_last_operator_benchmark.csv", csv_text)

        for scn in json_data["scenarios"]:
            scn_id = scn["id"]
            for ev in scn["visual_evidence"]:
                rel = ev["relative_url"].lstrip("/")
                # relative_url is /generated/<scenario_id>/<filename>
                filename = Path(rel).name
                disk_path = settings.generated_dir / scn_id / filename
                if disk_path.exists():
                    zf.write(disk_path, arcname=f"images/{scn_id}/{filename}")

    mem_zip.seek(0)
    return mem_zip.getvalue()


def build_images_zip(db: Session, only_valid: bool = True) -> bytes:
    """Create a ZIP archive containing only the generated PNG/SVG visual artifacts."""
    query = db.query(ScenarioRecord)
    if only_valid:
        query = query.filter(ScenarioRecord.validation_status == "valid")
    scenarios = query.order_by(ScenarioRecord.created_at.asc()).all()

    mem_zip = io.BytesIO()
    with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for scn in scenarios:
            for ev in scn.evidences:
                filename = Path(ev.relative_url.lstrip("/")).name
                disk_path = settings.generated_dir / scn.id / filename
                if disk_path.exists():
                    zf.write(disk_path, arcname=f"images/{scn.id}/{filename}")
    mem_zip.seek(0)
    return mem_zip.getvalue()


def serialize_evaluations_json(db: Session) -> Dict[str, Any]:
    """Export all persisted evaluation records and aggregate metrics."""
    from app.engines.evaluation_engine import compute_evaluation_metrics

    records = db.query(ModelEvaluationRecord).order_by(ModelEvaluationRecord.created_at.desc()).all()
    scenarios = db.query(ScenarioRecord.id, ScenarioRecord.is_healthy).all()
    healthy_map = {s.id: s.is_healthy for s in scenarios}
    metrics = compute_evaluation_metrics(records, healthy_map)

    return {
        "benchmark": "THE LAST OPERATOR",
        "version": "1.1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "evaluations": [
            {
                "id": r.id,
                "model_name": r.model_name,
                "submission_source": getattr(r, "submission_source", "manual"),
                "run_id": getattr(r, "run_id", None),
                "scenario_id": r.scenario_id,
                "task_id": r.task_id,
                "task_type": r.task_type,
                "submitted_response": r.submitted_response,
                "is_correct": r.is_correct,
                "score": r.score,
                "evidence_grounding_score": r.evidence_grounding_score,
                "matched_evidence_ids": r.matched_evidence_ids,
                "missing_evidence_ids": r.missing_evidence_ids,
                "false_positive": r.false_positive,
                "feedback": r.feedback,
                "breakdown": r.breakdown,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
    }
