import hashlib
import random
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.engines.fault_engine import (
    DOMAIN_FAULTS,
    generate_fault_state,
    pick_machine_profile,
)
from app.engines.ground_truth_engine import compute_ground_truth
from app.engines.task_engine import generate_tasks_for_scenario
from app.engines.visual_engine import generate_scenario_visuals
from app.models.entities import (
    ActivityLogRecord,
    ReasoningTaskRecord,
    ScenarioRecord,
    VisualEvidenceRecord,
)
from app.schemas.benchmark import DifficultyEnum, DomainEnum, GenerateScenarioRequest


DOMAIN_CODE = {
    DomainEnum.COMPONENT_DETERIORATION.value: "CD",
    DomainEnum.INSTRUMENT_INTERPRETATION.value: "II",
    DomainEnum.MAINTENANCE_REASONING.value: "MR",
}


def _assign_split(seed: int) -> str:
    """Deterministically map a seed family to train/validation/test (~60/20/20) to prevent leakage."""
    family = seed // 250
    bucket = int.from_bytes(hashlib.sha256(str(family).encode("utf-8")).digest()[:2], "big") % 10
    if bucket < 6:
        return "train"
    if bucket < 8:
        return "validation"
    return "test"


def _deterministic_scenario_id(domain: str, seed: int, index: int) -> str:
    code = DOMAIN_CODE.get(domain, "GN")
    digest = hashlib.sha1(f"{domain}:{seed}:{index}".encode("utf-8")).hexdigest()[:4].upper()
    return f"SCN-{code}-{seed % 10000:04d}-{index + 1:02d}{digest}"


def build_generation_plan(request: GenerateScenarioRequest) -> List[Dict[str, str]]:
    """Create a deterministic plan of (domain, fault_type, difficulty) items."""
    rng = random.Random(request.seed)
    domains = (
        [request.domain.value]
        if request.domain
        else [
            DomainEnum.COMPONENT_DETERIORATION.value,
            DomainEnum.INSTRUMENT_INTERPRETATION.value,
            DomainEnum.MAINTENANCE_REASONING.value,
        ]
    )
    difficulties = (
        [request.difficulty.value]
        if request.difficulty
        else [DifficultyEnum.EASY.value, DifficultyEnum.MEDIUM.value, DifficultyEnum.HARD.value]
    )

    plan: List[Dict[str, str]] = []
    for i in range(request.quantity):
        domain = domains[i % len(domains)]
        difficulty = difficulties[i % len(difficulties)]

        if request.fault_type:
            fault_type = request.fault_type.value
        else:
            candidates = list(DOMAIN_FAULTS[domain])
            if not request.include_healthy:
                candidates = [
                    f for f in candidates if f not in ("healthy_normal", "normal_instrument_conditions")
                ]
            # Balance healthy vs faulty (~20-25% healthy when included)
            fault_type = candidates[i % len(candidates)]
            if i >= len(candidates):
                fault_type = rng.choice(candidates)

        plan.append(
            {
                "domain": domain,
                "fault_type": fault_type,
                "difficulty": difficulty,
            }
        )
    return plan


def generate_scenarios(db: Session, request: GenerateScenarioRequest) -> List[ScenarioRecord]:
    """Generate scenarios, visuals, ground truth, and tasks deterministically."""
    plan = build_generation_plan(request)
    created_records: List[ScenarioRecord] = []

    for idx, item in enumerate(plan):
        item_seed = request.seed + idx * 131
        rng = random.Random(item_seed)

        domain = item["domain"]
        fault_type = item["fault_type"]
        difficulty = item["difficulty"]

        scenario_id = _deterministic_scenario_id(domain, request.seed, idx)
        # Ensure uniqueness if user re-runs same seed without clearing
        existing = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
        if existing:
            suffix = hashlib.sha1(f"{scenario_id}:{rng.random()}".encode("utf-8")).hexdigest()[:3].upper()
            scenario_id = f"{scenario_id}-{suffix}"

        machine_type, machine_config = pick_machine_profile(domain, fault_type, rng)
        fault_state = generate_fault_state(
            domain=domain,
            fault_type=fault_type,
            difficulty=difficulty,
            machine_config=machine_config,
            rng=rng,
        )

        evidences = generate_scenario_visuals(
            scenario_id=scenario_id,
            seed=item_seed,
            domain=domain,
            machine_type=machine_type,
            machine_config=machine_config,
            operating_conditions=fault_state["operating_conditions"],
            instrument_readings=fault_state["instrument_readings"],
            component_metrics=fault_state["component_metrics"],
            fault_type=fault_type,
            is_healthy=fault_state["is_healthy"],
        )

        ground_truth = compute_ground_truth(
            scenario_id=scenario_id,
            domain=domain,
            machine_type=machine_type,
            machine_configuration=machine_config,
            operating_conditions=fault_state["operating_conditions"],
            instrument_readings=fault_state["instrument_readings"],
            component_metrics=fault_state["component_metrics"],
            evidences=evidences,
        )

        tasks = generate_tasks_for_scenario(
            scenario_id=scenario_id,
            domain=domain,
            difficulty=difficulty,
            machine_type=machine_type,
            machine_configuration=machine_config,
            instrument_readings=fault_state["instrument_readings"],
            component_metrics=fault_state["component_metrics"],
            evidences=evidences,
            ground_truth=ground_truth,
        )

        record = ScenarioRecord(
            id=scenario_id,
            seed=item_seed,
            domain=domain,
            machine_type=machine_type,
            machine_configuration=machine_config,
            operating_conditions=fault_state["operating_conditions"],
            fault_category=ground_truth["fault_category"],
            fault_type=ground_truth["fault_type"],
            fault_severity=ground_truth["fault_severity"],
            is_healthy=not ground_truth["fault_present"],
            instrument_readings=fault_state["instrument_readings"],
            component_metrics=fault_state["component_metrics"],
            difficulty=difficulty,
            ground_truth=ground_truth,
            validation_status="pending",
            validation_errors=[],
            dataset_version="1.1.0",
            split=_assign_split(item_seed),
        )
        db.add(record)

        for ev in evidences:
            db.add(
                VisualEvidenceRecord(
                    id=ev["id"],
                    scenario_id=scenario_id,
                    evidence_type=ev["evidence_type"],
                    title=ev["title"],
                    file_path=ev["file_path"],
                    relative_url=ev["relative_url"],
                    file_format=ev["file_format"],
                    width=ev["width"],
                    height=ev["height"],
                    metadata_snapshot=ev["metadata_snapshot"],
                )
            )

        for task in tasks:
            db.add(
                ReasoningTaskRecord(
                    id=task["id"],
                    scenario_id=scenario_id,
                    task_type=task["task_type"],
                    difficulty=task["difficulty"],
                    question=task["question"],
                    expected_answer=task["expected_answer"],
                    expected_labels=task["expected_labels"],
                    evidence_references=task["evidence_references"],
                    evaluation_criteria=task["evaluation_criteria"],
                    reasoning_explanation=task["reasoning_explanation"],
                )
            )

        created_records.append(record)

    db.add(
        ActivityLogRecord(
            event_type="scenario_generation",
            message=f"Generated {len(created_records)} scenario(s) with base seed {request.seed}.",
            details={
                "count": len(created_records),
                "seed": request.seed,
                "domain": request.domain.value if request.domain else "mixed",
            },
        )
    )
    db.commit()
    for rec in created_records:
        db.refresh(rec)
    return created_records
