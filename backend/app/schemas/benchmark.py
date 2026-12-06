from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DomainEnum(str, Enum):
    COMPONENT_DETERIORATION = "component_deterioration"
    INSTRUMENT_INTERPRETATION = "instrument_interpretation"
    MAINTENANCE_REASONING = "maintenance_reasoning"


class DifficultyEnum(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SeverityEnum(str, Enum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    CRITICAL = "critical"


class FaultCategoryEnum(str, Enum):
    HEALTHY = "healthy"
    COMPONENT_DETERIORATION = "component_deterioration"
    INSTRUMENT_INTERPRETATION = "instrument_interpretation"
    COMPOUND_MAINTENANCE = "compound_maintenance"


class FaultTypeEnum(str, Enum):
    HEALTHY_NORMAL = "healthy_normal"
    WORN_GEAR = "worn_gear"
    DAMAGED_BEARING = "damaged_bearing"
    SURFACE_CRACK = "surface_crack"
    SHAFT_MISALIGNMENT = "shaft_misalignment"
    ABNORMAL_PRESSURE = "abnormal_pressure"
    EXCESSIVE_TEMPERATURE = "excessive_temperature"
    WARNING_INDICATOR_ACTIVATION = "warning_indicator_activation"
    NORMAL_INSTRUMENT_CONDITIONS = "normal_instrument_conditions"
    GEARBOX_WEAR_OVERHEAT = "gearbox_wear_overheat"
    BEARING_SEIZURE_RISK = "bearing_seizure_risk"
    PRESSURE_SEAL_FAILURE = "pressure_seal_failure"
    ALIGNMENT_VIBRATION_FAULT = "alignment_vibration_fault"


class TaskTypeEnum(str, Enum):
    FAULT_IDENTIFICATION = "fault_identification"
    INSTRUMENT_INTERPRETATION = "instrument_interpretation"
    EVIDENCE_GROUNDING = "evidence_grounding"
    SEVERITY_ASSESSMENT = "severity_assessment"
    MULTI_EVIDENCE_REASONING = "multi_evidence_reasoning"


class VisualEvidenceSchema(BaseModel):
    id: str
    scenario_id: str
    evidence_type: str
    title: str
    file_path: str
    relative_url: str
    file_format: str
    width: int
    height: int
    metadata_snapshot: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ReasoningTaskSchema(BaseModel):
    id: str
    scenario_id: str
    task_type: str
    difficulty: str
    question: str
    expected_answer: str
    expected_labels: Dict[str, Any] = Field(default_factory=dict)
    evidence_references: List[str] = Field(default_factory=list)
    evaluation_criteria: Dict[str, Any] = Field(default_factory=dict)
    reasoning_explanation: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ScenarioSchema(BaseModel):
    id: str
    seed: int
    domain: str
    machine_type: str
    machine_configuration: Dict[str, Any]
    operating_conditions: Dict[str, Any]
    fault_category: str
    fault_type: str
    fault_severity: str
    is_healthy: bool
    instrument_readings: Dict[str, Any]
    component_metrics: Dict[str, Any]
    difficulty: str
    ground_truth: Dict[str, Any]
    validation_status: str
    validation_errors: List[str] = Field(default_factory=list)
    dataset_version: str = "1.1.0"
    split: str = "train"
    created_at: datetime
    evidences: List[VisualEvidenceSchema] = Field(default_factory=list)
    tasks: List[ReasoningTaskSchema] = Field(default_factory=list)

    class Config:
        from_attributes = True


class ScenarioSummarySchema(BaseModel):
    id: str
    seed: int
    domain: str
    machine_type: str
    fault_category: str
    fault_type: str
    fault_severity: str
    is_healthy: bool
    difficulty: str
    validation_status: str
    dataset_version: str = "1.1.0"
    split: str = "train"
    evidence_count: int
    task_count: int
    thumbnail_url: Optional[str] = None
    created_at: datetime


class GenerateScenarioRequest(BaseModel):
    domain: Optional[DomainEnum] = None
    fault_type: Optional[FaultTypeEnum] = None
    difficulty: Optional[DifficultyEnum] = None
    quantity: int = Field(default=3, ge=1, le=50)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    include_healthy: bool = True
    auto_validate: bool = True
    clear_existing: bool = False


class GenerateScenarioResponse(BaseModel):
    generated_count: int
    valid_count: int
    invalid_count: int
    seed: int
    scenarios: List[ScenarioSummarySchema]
    validation_summary: Dict[str, Any]


class ValidationErrorEntry(BaseModel):
    scenario_id: str
    domain: str
    fault_type: str
    errors: List[str]


class ValidationReportSchema(BaseModel):
    id: str
    total_samples: int
    valid_samples: int
    invalid_samples: int
    errors_by_scenario: List[ValidationErrorEntry] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    class Config:
        from_attributes = True


class EvaluationSubmitRequest(BaseModel):
    model_name: str = Field(..., min_length=1, max_length=128)
    scenario_id: str
    task_id: str
    submitted_response: str = Field(..., min_length=1)


class EvaluationResultSchema(BaseModel):
    id: str
    model_name: str
    scenario_id: str
    task_id: str
    task_type: str
    submission_source: str = "manual"
    run_id: Optional[str] = None
    submitted_response: str
    is_correct: bool
    score: float
    evidence_grounding_score: float
    matched_evidence_ids: List[str]
    missing_evidence_ids: List[str]
    false_positive: bool
    feedback: str
    breakdown: Dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True


class EvaluationAggregateMetrics(BaseModel):
    total_evaluations: int
    models_evaluated: List[str]
    fault_identification_accuracy: Optional[float] = None
    instrument_interpretation_accuracy: Optional[float] = None
    severity_accuracy: Optional[float] = None
    evidence_grounding_score: Optional[float] = None
    multi_evidence_reasoning_accuracy: Optional[float] = None
    false_positive_rate: Optional[float] = None
    overall_benchmark_score: Optional[float] = None
    per_model_breakdown: List[Dict[str, Any]] = Field(default_factory=list)


class EvaluationListResponse(BaseModel):
    metrics: EvaluationAggregateMetrics
    results: List[EvaluationResultSchema]


class DashboardStatsSchema(BaseModel):
    total_scenarios: int
    validated_scenarios: int
    invalid_scenarios: int
    pending_scenarios: int
    total_tasks: int
    total_visuals: int
    total_evaluations: int
    healthy_count: int
    faulty_count: int
    configured_models_count: int = 0
    completed_runs_count: int = 0
    dataset_health_pct: float
    domain_distribution: List[Dict[str, Any]]
    fault_distribution: List[Dict[str, Any]]
    difficulty_distribution: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    database_connected: bool
    generated_dir_ready: bool
    dataset_dir_ready: bool
    scenario_count: int


class ProviderStatusSchema(BaseModel):
    provider: str
    display_name: str
    configured: bool
    configuration_status: str
    default_model: str
    env_var: str
    models_count: int


class AvailableModelSchema(BaseModel):
    provider: str
    model_name: str
    display_name: str
    model_version: str
    input_capabilities: List[str]
    configuration_status: str
    notes: str = ""


class ModelConfigureRequest(BaseModel):
    provider: str = "gemini"
    model_name: str = "gemini-4-hydrogen"


class ModelConfigSchema(BaseModel):
    id: str
    provider: str
    model_name: str
    model_version: str
    input_capabilities: List[str]
    configuration_status: str
    created_at: datetime

    class Config:
        from_attributes = True


class InferenceRunRequest(BaseModel):
    scenario_id: str
    task_id: str
    provider: str = "gemini"
    model_name: str = "gemini-4-hydrogen"
    auto_evaluate: bool = True


class InferenceBatchRequest(BaseModel):
    provider: str = "gemini"
    model_name: str = "gemini-4-hydrogen"
    scenario_ids: Optional[List[str]] = None
    limit: int = Field(default=5, ge=1, le=30)
    task_type: Optional[str] = None
    auto_evaluate: bool = True


class ModelResponseSchema(BaseModel):
    id: str
    run_id: str
    raw_response: str
    parsed_response_json: Dict[str, Any] = Field(default_factory=dict)
    token_usage: Dict[str, Any] = Field(default_factory=dict)
    response_timestamp: datetime

    class Config:
        from_attributes = True


class ModelRunSchema(BaseModel):
    id: str
    scenario_id: str
    task_id: str
    model_config_id: Optional[str] = None
    provider: str
    model_name: str
    execution_status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    latency_ms: Optional[float] = None
    error_message: Optional[str] = None
    response: Optional[ModelResponseSchema] = None

    class Config:
        from_attributes = True


class InferenceRunResultSchema(BaseModel):
    run: ModelRunSchema
    response: Optional[ModelResponseSchema] = None
    evaluation: Optional[EvaluationResultSchema] = None


class InferenceBatchResultSchema(BaseModel):
    provider: str
    model_name: str
    requested_count: int
    completed_count: int
    failed_count: int
    results: List[InferenceRunResultSchema]
