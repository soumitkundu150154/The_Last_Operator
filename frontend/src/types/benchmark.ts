export type DomainType =
  | 'component_deterioration'
  | 'instrument_interpretation'
  | 'maintenance_reasoning';

export type DifficultyType = 'easy' | 'medium' | 'hard';

export type ValidationStatus = 'valid' | 'invalid' | 'pending';

export interface VisualEvidence {
  id: string;
  scenario_id: string;
  evidence_type: string;
  title: string;
  file_path: string;
  relative_url: string;
  file_format: string;
  width: number;
  height: number;
  metadata_snapshot: Record<string, unknown>;
}

export interface ReasoningTask {
  id: string;
  scenario_id: string;
  task_type: string;
  difficulty: DifficultyType;
  question: string;
  expected_answer: string;
  expected_labels: Record<string, unknown>;
  evidence_references: string[];
  evaluation_criteria: Record<string, unknown>;
  reasoning_explanation: string;
}

export interface ScenarioSummary {
  id: string;
  seed: number;
  domain: DomainType;
  machine_type: string;
  fault_category: string;
  fault_type: string;
  fault_severity: string;
  is_healthy: boolean;
  difficulty: DifficultyType;
  validation_status: ValidationStatus;
  dataset_version?: string;
  split?: string;
  evidence_count: number;
  task_count: number;
  thumbnail_url: string | null;
  created_at: string;
}

export interface WarningLamp {
  id: string;
  label: string;
  state: string;
  active: boolean;
  color: string;
}

export interface ScenarioDetail {
  id: string;
  seed: number;
  domain: DomainType;
  machine_type: string;
  machine_configuration: Record<string, unknown>;
  operating_conditions: Record<string, unknown>;
  fault_category: string;
  fault_type: string;
  fault_severity: string;
  is_healthy: boolean;
  instrument_readings: {
    pressure_bar: number;
    pressure_normal_min: number;
    pressure_normal_max: number;
    temperature_c: number;
    temperature_normal_min: number;
    temperature_normal_max: number;
    vibration_mm_s: number;
    vibration_normal_max: number;
    warning_lamps: WarningLamp[];
  };
  component_metrics: Record<string, unknown>;
  difficulty: DifficultyType;
  ground_truth: {
    fault_present: boolean;
    fault_category: string;
    fault_type: string;
    fault_severity: string;
    expected_evidence_ids: string[];
    reasoning_steps: string[];
    summary_answer: string;
    instrument_status: Record<string, unknown>;
    component_status: Record<string, unknown>;
  };
  validation_status: ValidationStatus;
  validation_errors: string[];
  dataset_version?: string;
  split?: string;
  created_at: string;
  evidences: VisualEvidence[];
  tasks: ReasoningTask[];
}

export interface DashboardStats {
  total_scenarios: number;
  validated_scenarios: number;
  invalid_scenarios: number;
  pending_scenarios: number;
  total_tasks: number;
  total_visuals: number;
  total_evaluations: number;
  healthy_count: number;
  faulty_count: number;
  configured_models_count?: number;
  completed_runs_count?: number;
  dataset_health_pct: number;
  domain_distribution: { name: string; key: string; count: number }[];
  fault_distribution: { name: string; key: string; count: number }[];
  difficulty_distribution: { name: string; key: string; count: number }[];
  recent_activity: {
    id: number;
    event_type: string;
    message: string;
    details: Record<string, unknown>;
    created_at: string | null;
  }[];
}

export interface GenerateScenarioPayload {
  domain?: DomainType | null;
  fault_type?: string | null;
  difficulty?: DifficultyType | null;
  quantity: number;
  seed: number;
  include_healthy: boolean;
  auto_validate: boolean;
  clear_existing: boolean;
}

export interface GenerateScenarioResponse {
  generated_count: number;
  valid_count: number;
  invalid_count: number;
  seed: number;
  scenarios: ScenarioSummary[];
  validation_summary: Record<string, unknown>;
}

export interface ValidationReport {
  id: string;
  total_samples: number;
  valid_samples: number;
  invalid_samples: number;
  errors_by_scenario: {
    scenario_id: string;
    domain: string;
    fault_type: string;
    errors: string[];
  }[];
  summary: {
    pass_rate_pct?: number;
    orphan_tasks_detected?: number;
    checks_executed?: string[];
  };
  created_at: string;
}

export interface EvaluationResult {
  id: string;
  model_name: string;
  scenario_id: string;
  task_id: string;
  task_type: string;
  submission_source?: string;
  run_id?: string | null;
  submitted_response: string;
  is_correct: boolean;
  score: number;
  evidence_grounding_score: number;
  matched_evidence_ids: string[];
  missing_evidence_ids: string[];
  false_positive: boolean;
  feedback: string;
  breakdown: Record<string, unknown>;
  created_at: string;
}

export interface EvaluationMetrics {
  total_evaluations: number;
  models_evaluated: string[];
  fault_identification_accuracy: number | null;
  instrument_interpretation_accuracy: number | null;
  severity_accuracy: number | null;
  evidence_grounding_score: number | null;
  multi_evidence_reasoning_accuracy: number | null;
  false_positive_rate: number | null;
  overall_benchmark_score: number | null;
  per_model_breakdown: {
    model_name: string;
    evaluations: number;
    manual_count?: number;
    inference_count?: number;
    accuracy_pct: number;
    overall_score_pct: number;
    evidence_grounding_pct: number;
    false_positive_rate_pct: number | null;
  }[];
}

export interface EvaluationListResponse {
  metrics: EvaluationMetrics;
  results: EvaluationResult[];
}

export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  database_connected: boolean;
  generated_dir_ready: boolean;
  dataset_dir_ready: boolean;
  scenario_count: number;
}

export interface ProviderStatus {
  provider: string;
  display_name: string;
  configured: boolean;
  configuration_status: string;
  default_model: string;
  env_var: string;
  models_count: number;
}

export interface AvailableModel {
  provider: string;
  model_name: string;
  display_name: string;
  model_version: string;
  input_capabilities: string[];
  configuration_status: string;
  notes: string;
}

export interface ModelResponseData {
  id: string;
  run_id: string;
  raw_response: string;
  parsed_response_json: Record<string, unknown>;
  token_usage: Record<string, unknown>;
  response_timestamp: string;
}

export interface ModelRun {
  id: string;
  scenario_id: string;
  task_id: string;
  model_config_id: string | null;
  provider: string;
  model_name: string;
  execution_status: string;
  started_at: string;
  completed_at: string | null;
  latency_ms: number | null;
  error_message: string | null;
  response: ModelResponseData | null;
}

export interface InferenceRunResult {
  run: ModelRun;
  response: ModelResponseData | null;
  evaluation: EvaluationResult | null;
}

export interface InferenceBatchResult {
  provider: string;
  model_name: string;
  requested_count: number;
  completed_count: number;
  failed_count: number;
  results: InferenceRunResult[];
}
