from sqlalchemy.orm import Session

from app.engines.export_engine import serialize_benchmark_csv, serialize_benchmark_json
from app.engines.scenario_engine import generate_scenarios
from app.engines.validation_engine import run_validation_suite
from app.models.entities import ScenarioRecord
from app.schemas.benchmark import DomainEnum, GenerateScenarioRequest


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
