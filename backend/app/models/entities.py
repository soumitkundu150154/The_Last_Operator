from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utc_now():
    return datetime.now(timezone.utc)


class ScenarioRecord(Base):
    __tablename__ = "scenarios"

    id = Column(String(64), primary_key=True, index=True)
    seed = Column(Integer, nullable=False, index=True)
    domain = Column(String(64), nullable=False, index=True)
    machine_type = Column(String(128), nullable=False)
    machine_configuration = Column(JSON, nullable=False)
    operating_conditions = Column(JSON, nullable=False)
    fault_category = Column(String(64), nullable=False, index=True)
    fault_type = Column(String(64), nullable=False, index=True)
    fault_severity = Column(String(32), nullable=False, index=True)
    is_healthy = Column(Boolean, nullable=False, default=False)
    instrument_readings = Column(JSON, nullable=False)
    component_metrics = Column(JSON, nullable=False)
    difficulty = Column(String(32), nullable=False, index=True)
    ground_truth = Column(JSON, nullable=False)
    validation_status = Column(String(32), nullable=False, default="pending", index=True)
    validation_errors = Column(JSON, nullable=False, default=list)
    dataset_version = Column(String(32), nullable=False, default="1.1.0")
    split = Column(String(32), nullable=False, default="train", index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    evidences = relationship(
        "VisualEvidenceRecord",
        back_populates="scenario",
        cascade="all, delete-orphan",
        order_by="VisualEvidenceRecord.id",
    )
    tasks = relationship(
        "ReasoningTaskRecord",
        back_populates="scenario",
        cascade="all, delete-orphan",
        order_by="ReasoningTaskRecord.id",
    )
    evaluations = relationship(
        "ModelEvaluationRecord",
        back_populates="scenario",
        cascade="all, delete-orphan",
    )


class VisualEvidenceRecord(Base):
    __tablename__ = "visual_evidences"

    id = Column(String(80), primary_key=True, index=True)
    scenario_id = Column(String(64), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type = Column(String(64), nullable=False)
    title = Column(String(200), nullable=False)
    file_path = Column(String(512), nullable=False)
    relative_url = Column(String(512), nullable=False)
    file_format = Column(String(16), nullable=False)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    metadata_snapshot = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    scenario = relationship("ScenarioRecord", back_populates="evidences")


class ReasoningTaskRecord(Base):
    __tablename__ = "reasoning_tasks"

    id = Column(String(80), primary_key=True, index=True)
    scenario_id = Column(String(64), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    task_type = Column(String(64), nullable=False, index=True)
    difficulty = Column(String(32), nullable=False, index=True)
    question = Column(Text, nullable=False)
    expected_answer = Column(Text, nullable=False)
    expected_labels = Column(JSON, nullable=False, default=dict)
    evidence_references = Column(JSON, nullable=False, default=list)
    evaluation_criteria = Column(JSON, nullable=False, default=dict)
    reasoning_explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    scenario = relationship("ScenarioRecord", back_populates="tasks")
    evaluations = relationship(
        "ModelEvaluationRecord",
        back_populates="task",
        cascade="all, delete-orphan",
    )


class ValidationReportRecord(Base):
    __tablename__ = "validation_reports"

    id = Column(String(64), primary_key=True, index=True)
    total_samples = Column(Integer, nullable=False)
    valid_samples = Column(Integer, nullable=False)
    invalid_samples = Column(Integer, nullable=False)
    errors_by_scenario = Column(JSON, nullable=False, default=list)
    summary = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class ModelConfigRecord(Base):
    __tablename__ = "model_configs"

    id = Column(String(64), primary_key=True, index=True)
    provider = Column(String(64), nullable=False, index=True)
    model_name = Column(String(128), nullable=False, index=True)
    model_version = Column(String(64), nullable=False, default="latest")
    input_capabilities = Column(JSON, nullable=False, default=lambda: ["text", "image"])
    configuration_status = Column(String(32), nullable=False, default="unconfigured")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    runs = relationship("ModelRunRecord", back_populates="model_config")


class ModelRunRecord(Base):
    __tablename__ = "model_runs"

    id = Column(String(64), primary_key=True, index=True)
    scenario_id = Column(String(64), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String(80), ForeignKey("reasoning_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    model_config_id = Column(String(64), ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True, index=True)
    provider = Column(String(64), nullable=False)
    model_name = Column(String(128), nullable=False)
    execution_status = Column(String(32), nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    latency_ms = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)

    model_config = relationship("ModelConfigRecord", back_populates="runs")
    response = relationship(
        "ModelResponseRecord",
        back_populates="run",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ModelResponseRecord(Base):
    __tablename__ = "model_responses"

    id = Column(String(64), primary_key=True, index=True)
    run_id = Column(String(64), ForeignKey("model_runs.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    raw_response = Column(Text, nullable=False)
    parsed_response_json = Column(JSON, nullable=False, default=dict)
    token_usage = Column(JSON, nullable=False, default=dict)
    response_timestamp = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    run = relationship("ModelRunRecord", back_populates="response")


class ModelEvaluationRecord(Base):
    __tablename__ = "model_evaluations"

    id = Column(String(64), primary_key=True, index=True)
    model_name = Column(String(128), nullable=False, index=True)
    scenario_id = Column(String(64), ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String(80), ForeignKey("reasoning_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    task_type = Column(String(64), nullable=False)
    submission_source = Column(String(32), nullable=False, default="manual", index=True)
    run_id = Column(String(64), ForeignKey("model_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    submitted_response = Column(Text, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    score = Column(Float, nullable=False)
    evidence_grounding_score = Column(Float, nullable=False)
    matched_evidence_ids = Column(JSON, nullable=False, default=list)
    missing_evidence_ids = Column(JSON, nullable=False, default=list)
    false_positive = Column(Boolean, nullable=False, default=False)
    feedback = Column(Text, nullable=False)
    breakdown = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    scenario = relationship("ScenarioRecord", back_populates="evaluations")
    task = relationship("ReasoningTaskRecord", back_populates="evaluations")


class ActivityLogRecord(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(64), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
