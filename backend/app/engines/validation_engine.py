from pathlib import Path
from typing import Any, Dict, List
import uuid

from sqlalchemy.orm import Session

from app.engines.ground_truth_engine import compute_ground_truth
from app.models.entities import (
    ActivityLogRecord,
    ReasoningTaskRecord,
    ScenarioRecord,
    ValidationReportRecord,
    VisualEvidenceRecord,
)
from app.schemas.benchmark import FaultCategoryEnum, FaultTypeEnum, SeverityEnum


VALID_FAULT_TYPES = {e.value for e in FaultTypeEnum}
VALID_FAULT_CATEGORIES = {e.value for e in FaultCategoryEnum}
VALID_SEVERITIES = {e.value for e in SeverityEnum}


def _check_visual_metadata_consistency(
    ev: VisualEvidenceRecord,
    scenario: ScenarioRecord,
) -> List[str]:
    """Verify visual evidence metadata_snapshot matches the parent scenario's telemetry and metrics."""
    errors: List[str] = []
    if ev.scenario_id != scenario.id:
        errors.append(f"Visual {ev.id} references mismatched scenario_id '{ev.scenario_id}'.")

    snap = ev.metadata_snapshot or {}
    comp = scenario.component_metrics or {}
    inst = scenario.instrument_readings or {}

    expected_pairs: Dict[str, Any] = {}
    if ev.evidence_type in ("gear_inspection", "gear_comparison"):
        expected_pairs = {
            "tooth_wear_pct": comp.get("tooth_wear_pct"),
            "chipped_teeth_count": comp.get("chipped_teeth_count"),
        }
    elif ev.evidence_type == "bearing_inspection":
        expected_pairs = {
            "bearing_spall_count": comp.get("bearing_spall_count"),
            "bearing_clearance_mm": comp.get("bearing_clearance_mm"),
        }
    elif ev.evidence_type == "surface_crack":
        expected_pairs = {
            "crack_length_mm": comp.get("crack_length_mm"),
            "crack_depth_mm": comp.get("crack_depth_mm"),
            "crack_location": comp.get("crack_location"),
        }
    elif ev.evidence_type == "pressure_gauge":
        expected_pairs = {
            "pressure_bar": inst.get("pressure_bar"),
            "normal_min": inst.get("pressure_normal_min"),
            "normal_max": inst.get("pressure_normal_max"),
        }
    elif ev.evidence_type == "temperature_gauge":
        expected_pairs = {
            "temperature_c": inst.get("temperature_c"),
            "normal_min": inst.get("temperature_normal_min"),
            "normal_max": inst.get("temperature_normal_max"),
        }
    elif ev.evidence_type == "warning_panel":
        expected_active = sorted(
            l["id"] for l in inst.get("warning_lamps", []) if l.get("active")
        )
        snap_active = sorted(snap.get("active_lamps") or [])
        if snap_active != expected_active:
            errors.append(
                f"Visual {ev.id} metadata_snapshot active_lamps={snap_active} "
                f"disagrees with scenario warning_lamps={expected_active}."
            )
    elif ev.evidence_type == "machine_schematic":
        expected_pairs = {
            "shaft_offset_mm": comp.get("shaft_offset_mm"),
            "shaft_angle_deg": comp.get("shaft_angle_deg"),
        }
    elif ev.evidence_type == "evidence_comparison":
        expected_pairs = {
            "pressure_bar": inst.get("pressure_bar"),
            "temperature_c": inst.get("temperature_c"),
            "vibration_mm_s": inst.get("vibration_mm_s"),
        }

    for key, expected_val in expected_pairs.items():
        if snap.get(key) != expected_val:
            errors.append(
                f"Visual {ev.id} metadata_snapshot['{key}']={snap.get(key)} "
                f"disagrees with scenario value {expected_val}."
            )

    return errors


def find_orphan_records(db: Session) -> Dict[str, List[str]]:
    """Detect any ReasoningTaskRecord or VisualEvidenceRecord without a valid parent ScenarioRecord."""
    valid_scenario_ids = {row[0] for row in db.query(ScenarioRecord.id).all()}

    all_tasks = db.query(ReasoningTaskRecord.id, ReasoningTaskRecord.scenario_id).all()
    orphan_task_ids = [
        t.id for t in all_tasks if not t.scenario_id or t.scenario_id not in valid_scenario_ids
    ]

    all_visuals = db.query(VisualEvidenceRecord.id, VisualEvidenceRecord.scenario_id).all()
    orphan_visual_ids = [
        v.id for v in all_visuals if not v.scenario_id or v.scenario_id not in valid_scenario_ids
    ]

    return {
        "orphan_task_ids": orphan_task_ids,
        "orphan_visual_ids": orphan_visual_ids,
    }


def validate_single_scenario(db: Session, scenario: ScenarioRecord) -> List[str]:
    """Validate one scenario against all structural, visual, telemetry, and ground-truth invariants."""
    errors: List[str] = []

    if not scenario.id or not scenario.id.strip():
        errors.append("Scenario is missing a valid ID.")

    if scenario.fault_type not in VALID_FAULT_TYPES:
        errors.append(f"Invalid fault_type '{scenario.fault_type}'.")
    if scenario.fault_category not in VALID_FAULT_CATEGORIES:
        errors.append(f"Invalid fault_category '{scenario.fault_category}'.")
    if scenario.fault_severity not in VALID_SEVERITIES:
        errors.append(f"Invalid fault_severity '{scenario.fault_severity}'.")

    # Instrument consistency checks
    inst = scenario.instrument_readings or {}
    p = inst.get("pressure_bar")
    p_min = inst.get("pressure_normal_min")
    p_max = inst.get("pressure_normal_max")
    t = inst.get("temperature_c")
    t_min = inst.get("temperature_normal_min")
    t_max = inst.get("temperature_normal_max")
    v = inst.get("vibration_mm_s")
    v_max = inst.get("vibration_normal_max")

    if any(val is None for val in (p, p_min, p_max, t, t_min, t_max, v, v_max)):
        errors.append("Missing required instrument reading fields.")
    else:
        if p_min >= p_max:
            errors.append(f"Inconsistent pressure bounds: min={p_min} >= max={p_max}.")
        if t_min >= t_max:
            errors.append(f"Inconsistent temperature bounds: min={t_min} >= max={t_max}.")
        if p < 0 or v < 0:
            errors.append(f"Negative physical reading detected (pressure={p}, vibration={v}).")

    # Visual evidence existence and metadata_snapshot consistency checks
    evidences = list(scenario.evidences)
    if not evidences:
        errors.append("Scenario has zero visual evidence records.")

    evidence_ids = set()
    evidence_dicts: List[Dict[str, Any]] = []
    for ev in evidences:
        evidence_ids.add(ev.id)
        ev_path = Path(ev.file_path)
        if not ev_path.exists() or not ev_path.is_file() or ev_path.stat().st_size == 0:
            errors.append(f"Missing or empty visual evidence file for {ev.id}: {ev.file_path}")
        errors.extend(_check_visual_metadata_consistency(ev, scenario))
        evidence_dicts.append(
            {
                "id": ev.id,
                "scenario_id": ev.scenario_id,
                "evidence_type": ev.evidence_type,
                "title": ev.title,
                "file_path": ev.file_path,
                "relative_url": ev.relative_url,
                "file_format": ev.file_format,
                "width": ev.width,
                "height": ev.height,
                "metadata_snapshot": ev.metadata_snapshot,
            }
        )

    # Recompute deterministic ground truth and verify exact alignment
    recomputed_gt = compute_ground_truth(
        scenario_id=scenario.id,
        domain=scenario.domain,
        machine_type=scenario.machine_type,
        machine_configuration=scenario.machine_configuration,
        operating_conditions=scenario.operating_conditions,
        instrument_readings=scenario.instrument_readings,
        component_metrics=scenario.component_metrics,
        evidences=evidence_dicts,
    )

    stored_gt = scenario.ground_truth or {}
    for key in ("fault_present", "fault_category", "fault_type", "fault_severity"):
        if stored_gt.get(key) != recomputed_gt.get(key):
            errors.append(
                f"Ground-truth mismatch on '{key}': stored={stored_gt.get(key)} vs recomputed={recomputed_gt.get(key)}."
            )

    stored_ev_ids = sorted(stored_gt.get("expected_evidence_ids") or [])
    recomputed_ev_ids = sorted(recomputed_gt.get("expected_evidence_ids") or [])
    if stored_ev_ids != recomputed_ev_ids:
        errors.append(
            f"Ground-truth mismatch on 'expected_evidence_ids': stored={stored_ev_ids} vs recomputed={recomputed_ev_ids}."
        )

    if scenario.fault_type != recomputed_gt["fault_type"]:
        errors.append(
            f"Scenario fault_type '{scenario.fault_type}' disagrees with computed '{recomputed_gt['fault_type']}'."
        )
    if scenario.fault_severity != recomputed_gt["fault_severity"]:
        errors.append(
            f"Scenario fault_severity '{scenario.fault_severity}' disagrees with computed '{recomputed_gt['fault_severity']}'."
        )

    # Normal scenario purity check
    if scenario.is_healthy:
        if scenario.fault_category != "healthy":
            errors.append(f"Healthy scenario has non-healthy fault_category '{scenario.fault_category}'.")
        if scenario.fault_type not in ("healthy_normal", "normal_instrument_conditions"):
            errors.append(f"Healthy scenario contains fault label '{scenario.fault_type}'.")
        if scenario.fault_severity != "none":
            errors.append(f"Healthy scenario has non-none severity '{scenario.fault_severity}'.")
        if recomputed_gt["fault_present"]:
            errors.append("Healthy scenario triggers fault detection rules.")
        active_lamps = [l for l in inst.get("warning_lamps", []) if l.get("active")]
        if active_lamps:
            errors.append(f"Healthy scenario has active warning lamps: {[l['id'] for l in active_lamps]}.")

    # Task & answerability checks
    tasks = list(scenario.tasks)
    if not tasks:
        errors.append("Scenario has zero reasoning tasks.")

    for task in tasks:
        if task.scenario_id != scenario.id:
            errors.append(f"Task {task.id} references mismatched scenario_id '{task.scenario_id}'.")
        if not task.evidence_references:
            errors.append(f"Task {task.id} has no evidence references; question may not be answerable.")
        else:
            missing_refs = [ref for ref in task.evidence_references if ref not in evidence_ids]
            if missing_refs:
                errors.append(f"Task {task.id} references missing evidence IDs: {missing_refs}.")

    return errors


def run_validation_suite(db: Session, scenario_ids: List[str] | None = None) -> ValidationReportRecord:
    """Validate target scenarios (or all scenarios) and persist a ValidationReportRecord."""
    query = db.query(ScenarioRecord)
    if scenario_ids:
        query = query.filter(ScenarioRecord.id.in_(scenario_ids))
    scenarios = query.order_by(ScenarioRecord.created_at.desc()).all()

    total_samples = len(scenarios)
    valid_samples = 0
    invalid_samples = 0
    errors_by_scenario: List[Dict[str, Any]] = []

    for scn in scenarios:
        errs = validate_single_scenario(db, scn)
        scn.validation_errors = errs
        if errs:
            scn.validation_status = "invalid"
            invalid_samples += 1
            errors_by_scenario.append(
                {
                    "scenario_id": scn.id,
                    "domain": scn.domain,
                    "fault_type": scn.fault_type,
                    "errors": errs,
                }
            )
        else:
            scn.validation_status = "valid"
            valid_samples += 1

    orphans = find_orphan_records(db)
    orphan_tasks = orphans["orphan_task_ids"]
    orphan_visuals = orphans["orphan_visual_ids"]

    report_id = f"VAL-{uuid.uuid4().hex[:8].upper()}"
    pass_rate = round((valid_samples / total_samples) * 100.0, 2) if total_samples > 0 else 0.0
    report = ValidationReportRecord(
        id=report_id,
        total_samples=total_samples,
        valid_samples=valid_samples,
        invalid_samples=invalid_samples,
        errors_by_scenario=errors_by_scenario,
        summary={
            "pass_rate_pct": pass_rate,
            "orphan_tasks_detected": len(orphan_tasks),
            "orphan_task_ids": orphan_tasks,
            "orphan_visuals_detected": len(orphan_visuals),
            "orphan_visual_ids": orphan_visuals,
            "checks_executed": [
                "scenario_id_integrity",
                "task_and_visual_foreign_key_integrity",
                "visual_file_existence",
                "visual_metadata_consistency",
                "deterministic_ground_truth_consistency",
                "expected_evidence_ids_consistency",
                "instrument_threshold_consistency",
                "fault_label_taxonomy_validity",
                "evidence_reference_resolution",
                "question_answerability_grounding",
                "healthy_baseline_purity",
                "orphan_visual_and_task_detection",
            ],
        },
    )
    db.add(report)
    db.add(
        ActivityLogRecord(
            event_type="validation_run",
            message=f"Validation completed: {valid_samples}/{total_samples} valid ({pass_rate}%).",
            details={"report_id": report_id, "valid": valid_samples, "invalid": invalid_samples},
        )
    )
    db.commit()
    db.refresh(report)
    return report
