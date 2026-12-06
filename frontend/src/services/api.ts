import type {
  AvailableModel,
  DashboardStats,
  EvaluationListResponse,
  EvaluationResult,
  GenerateScenarioPayload,
  GenerateScenarioResponse,
  HealthStatus,
  InferenceBatchResult,
  InferenceRunResult,
  ModelRun,
  ProviderStatus,
  ReasoningTask,
  ScenarioDetail,
  ScenarioSummary,
  ValidationReport,
} from '../types/benchmark';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }

  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthStatus>('/health'),
  getDashboardStats: () => request<DashboardStats>('/dashboard/stats'),

  generateScenarios: (payload: GenerateScenarioPayload) =>
    request<GenerateScenarioResponse>('/scenarios/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listScenarios: (params?: {
    search?: string;
    domain?: string;
    fault_type?: string;
    difficulty?: string;
    validation_status?: string;
    split?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.domain) qs.set('domain', params.domain);
    if (params?.fault_type) qs.set('fault_type', params.fault_type);
    if (params?.difficulty) qs.set('difficulty', params.difficulty);
    if (params?.validation_status) qs.set('validation_status', params.validation_status);
    if (params?.split) qs.set('split', params.split);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<ScenarioSummary[]>(`/scenarios${suffix}`);
  },

  getScenarioDetail: (scenarioId: string) =>
    request<ScenarioDetail>(`/scenarios/${encodeURIComponent(scenarioId)}`),

  getScenarioTasks: (scenarioId: string) =>
    request<ReasoningTask[]>(`/scenarios/${encodeURIComponent(scenarioId)}/tasks`),

  runValidation: () =>
    request<ValidationReport>('/validation/run', { method: 'POST' }),

  getValidationReport: () =>
    request<ValidationReport | null>('/validation/report'),

  submitEvaluation: (payload: {
    model_name: string;
    scenario_id: string;
    task_id: string;
    submitted_response: string;
  }) =>
    request<EvaluationResult>('/evaluation/submit', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getEvaluationResults: (modelName?: string) => {
    const suffix = modelName ? `?model_name=${encodeURIComponent(modelName)}` : '';
    return request<EvaluationListResponse>(`/evaluation/results${suffix}`);
  },

  getExportJsonUrl: (onlyValid = true) =>
    `${API_BASE}/export/json?only_valid=${onlyValid}`,

  getExportCsvUrl: (onlyValid = true) =>
    `${API_BASE}/export/csv?only_valid=${onlyValid}`,

  getExportPackageUrl: (onlyValid = true) =>
    `${API_BASE}/export/package?only_valid=${onlyValid}`,

  getExportImagesUrl: (onlyValid = true) =>
    `${API_BASE}/export/images?only_valid=${onlyValid}`,

  getExportEvaluationsUrl: () => `${API_BASE}/export/evaluations`,

  getProviders: () => request<ProviderStatus[]>('/models/providers'),

  getAvailableModels: (provider?: string) => {
    const suffix = provider ? `?provider=${encodeURIComponent(provider)}` : '';
    return request<AvailableModel[]>(`/models/available${suffix}`);
  },

  runInference: (payload: {
    scenario_id: string;
    task_id: string;
    provider?: string;
    model_name: string;
    auto_evaluate?: boolean;
  }) =>
    request<InferenceRunResult>('/inference/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runInferenceBatch: (payload: {
    provider?: string;
    model_name: string;
    scenario_ids?: string[];
    limit: number;
    task_type?: string | null;
    auto_evaluate?: boolean;
  }) =>
    request<InferenceBatchResult>('/inference/batch', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getInferenceRuns: (limit = 50) =>
    request<ModelRun[]>(`/inference/runs?limit=${limit}`),
};

export function resolveAssetUrl(relativeUrl: string): string {
  if (relativeUrl.startsWith('http')) return relativeUrl;
  const apiRoot = API_BASE.replace(/\/api\/v1\/?$/, '');
  if (apiRoot && apiRoot.startsWith('http')) {
    return `${apiRoot}${relativeUrl}`;
  }
  return relativeUrl;
}
