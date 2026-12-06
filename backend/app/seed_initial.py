from sqlalchemy.orm import Session

from app.engines.export_engine import serialize_benchmark_csv, serialize_benchmark_json
from app.engines.scenario_engine import _assign_split, generate_scenarios
from app.engines.validation_engine import run_validation_suite
from app.models.entities import ScenarioRecord
from app.schemas.benchmark import (
    DifficultyEnum,
    DomainEnum,
    FaultTypeEnum,
    GenerateScenarioRequest,
)


def ensure_initial_benchmark(db: Session) -> int:
    """
    Seed the initial reproducible 30-scenario benchmark (10 per domain)
    if the database is currently empty.
    """
    existing_count = db.query(ScenarioRecord).count()
    if existing_count > 0:
        return existing_count

    domain_seeds = [
        (DomainEnum.COMPONENT_DETERIORATION, 1001, 10),
        (DomainEnum.INSTRUMENT_INTERPRETATION, 2002, 10),
        (DomainEnum.MAINTENANCE_REASONING, 3003, 10),
    ]
    for domain, seed, qty in domain_seeds:
        req = GenerateScenarioRequest(
            domain=domain,
            quantity=qty,
            seed=seed,
            include_healthy=True,
            auto_validate=False,
            clear_existing=False,
        )
        generate_scenarios(db, req)

    run_validation_suite(db)
    serialize_benchmark_json(db, only_valid=True)
    serialize_benchmark_csv(db, only_valid=True)
    return db.query(ScenarioRecord).count()


def balance_benchmark_to_45(db: Session) -> int:
    """
    Incrementally expand and balance the benchmark dataset to 45 scenarios (15 per domain)
    without deleting any existing scenarios, visuals, tasks, or evaluations.
    Also backfills deterministic leakage-resistant train/validation/test splits.
    """
    # Ensure existing rows have deterministic splits assigned from their seed family
    existing_all = db.query(ScenarioRecord).all()
    for scn in existing_all:
        scn.split = _assign_split(scn.seed)
        scn.dataset_version = "1.1.0"
    db.commit()

    # Targeted additions for underrepresented fault classes & hard-negative baselines
    additions = [
        # Component Deterioration: +4 (from 11 -> 15)
        (DomainEnum.COMPONENT_DETERIORATION, FaultTypeEnum.SURFACE_CRACK, DifficultyEnum.MEDIUM, 5101),
        (DomainEnum.COMPONENT_DETERIORATION, FaultTypeEnum.SURFACE_CRACK, DifficultyEnum.HARD, 5351),
        (DomainEnum.COMPONENT_DETERIORATION, FaultTypeEnum.DAMAGED_BEARING, DifficultyEnum.HARD, 5601),
        (DomainEnum.COMPONENT_DETERIORATION, FaultTypeEnum.HEALTHY_NORMAL, DifficultyEnum.HARD, 5851),
        # Instrument Interpretation: +4 (from 11 -> 15)
        (DomainEnum.INSTRUMENT_INTERPRETATION, FaultTypeEnum.EXCESSIVE_TEMPERATURE, DifficultyEnum.EASY, 6102),
        (DomainEnum.INSTRUMENT_INTERPRETATION, FaultTypeEnum.EXCESSIVE_TEMPERATURE, DifficultyEnum.HARD, 6352),
        (DomainEnum.INSTRUMENT_INTERPRETATION, FaultTypeEnum.NORMAL_INSTRUMENT_CONDITIONS, DifficultyEnum.HARD, 6602),
        (DomainEnum.INSTRUMENT_INTERPRETATION, FaultTypeEnum.NORMAL_INSTRUMENT_CONDITIONS, DifficultyEnum.MEDIUM, 6852),
        # Maintenance Reasoning: +4 (from 11 -> 15)
        (DomainEnum.MAINTENANCE_REASONING, FaultTypeEnum.GEARBOX_WEAR_OVERHEAT, DifficultyEnum.MEDIUM, 7103),
        (DomainEnum.MAINTENANCE_REASONING, FaultTypeEnum.GEARBOX_WEAR_OVERHEAT, DifficultyEnum.HARD, 7353),
        (DomainEnum.MAINTENANCE_REASONING, FaultTypeEnum.PRESSURE_SEAL_FAILURE, DifficultyEnum.HARD, 7603),
        (DomainEnum.MAINTENANCE_REASONING, FaultTypeEnum.HEALTHY_NORMAL, DifficultyEnum.HARD, 7853),
    ]

    for domain, fault, diff, seed in additions:
        current_domain_count = db.query(ScenarioRecord).filter(ScenarioRecord.domain == domain.value).count()
        if current_domain_count >= 15:
            continue
        req = GenerateScenarioRequest(
            domain=domain,
            fault_type=fault,
            difficulty=diff,
            quantity=1,
            seed=seed,
            include_healthy=True,
            auto_validate=False,
            clear_existing=False,
        )
        generate_scenarios(db, req)

    run_validation_suite(db)
    serialize_benchmark_json(db, only_valid=True)
    serialize_benchmark_csv(db, only_valid=True)
    return db.query(ScenarioRecord).count()
