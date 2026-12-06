import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  KeyRound,
  Layers,
  Loader2,
  Play,
  XCircle,
} from 'lucide-react';
import { api, resolveAssetUrl } from '../services/api';
import type {
  AvailableModel,
  InferenceBatchResult,
  InferenceRunResult,
  ModelRun,
  ProviderStatus,
  ScenarioDetail,
  ScenarioSummary,
} from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

export const ModelLabPage: React.FC<{ onInferenceComplete: () => void }> = ({
  onInferenceComplete,
}) => {
  const [providers, setProviders] = useState<ProviderStatus[]>([]);
  const [models, setModels] = useState<AvailableModel[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>('gemini-4-hydrogen');
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('');
  const [scenarioDetail, setScenarioDetail] = useState<ScenarioDetail | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string>('');
  const [autoEvaluate, setAutoEvaluate] = useState<boolean>(true);
  const [batchLimit, setBatchLimit] = useState<number>(3);
  const [batchTaskType, setBatchTaskType] = useState<string>('fault_identification');

  const [runs, setRuns] = useState<ModelRun[]>([]);
  const [latestSingle, setLatestSingle] = useState<InferenceRunResult | null>(null);
  const [latestBatch, setLatestBatch] = useState<InferenceBatchResult | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [runningSingle, setRunningSingle] = useState<boolean>(false);
  const [runningBatch, setRunningBatch] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = async () => {
    setLoading(true);
    setError(null);
    try {
      const [provRes, modRes, scnRes, runRes] = await Promise.all([
        api.getProviders(),
        api.getAvailableModels(),
        api.listScenarios({ validation_status: 'valid' }),
        api.getInferenceRuns(30),
      ]);
      setProviders(provRes);
      setModels(modRes);
      setScenarios(scnRes);
      setRuns(runRes);
      if (scnRes.length > 0) {
        setSelectedScenarioId((prev) => prev || scnRes[0].id);
      }
      if (modRes.length > 0) {
        setSelectedModel((prev) => prev || modRes[0].model_name);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Model Lab workspace');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, []);

  useEffect(() => {
    if (!selectedScenarioId) return;
    let cancelled = false;
    api
      .getScenarioDetail(selectedScenarioId)
      .then((det) => {
        if (cancelled) return;
        setScenarioDetail(det);
        if (det.tasks.length > 0) {
          setSelectedTaskId(det.tasks[0].id);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load scenario');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedScenarioId]);

  const geminiProvider = providers.find((p) => p.provider === 'gemini');
  const isConfigured = Boolean(geminiProvider?.configured);
  const activeTask = scenarioDetail?.tasks.find((t) => t.id === selectedTaskId) || null;

  const handleSingleRun = async () => {
    if (!selectedScenarioId || !selectedTaskId) return;
    setRunningSingle(true);
    setError(null);
    setLatestBatch(null);
    try {
      const res = await api.runInference({
        scenario_id: selectedScenarioId,
        task_id: selectedTaskId,
        provider: 'gemini',
        model_name: selectedModel,
        auto_evaluate: autoEvaluate,
      });
      setLatestSingle(res);
      const updatedRuns = await api.getInferenceRuns(30);
      setRuns(updatedRuns);
      onInferenceComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Inference request failed');
    } finally {
      setRunningSingle(false);
    }
  };

  const handleBatchRun = async () => {
    setRunningBatch(true);
    setError(null);
    setLatestSingle(null);
    try {
      const res = await api.runInferenceBatch({
        provider: 'gemini',
        model_name: selectedModel,
        limit: batchLimit,
        task_type: batchTaskType || null,
        auto_evaluate: autoEvaluate,
      });
      setLatestBatch(res);
      const updatedRuns = await api.getInferenceRuns(30);
      setRuns(updatedRuns);
      onInferenceComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch inference failed');
    } finally {
      setRunningBatch(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          Model Lab — Multimodal Inference
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Execute real Vision-Language Model inference via Google Gemini against leak-free visual evidence and reasoning tasks.
        </p>
      </div>

      {/* Provider Configuration Status */}
      <div className="bg-graphite-900 border border-graphite-700 rounded p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <KeyRound className={`w-5 h-5 mt-0.5 ${isConfigured ? 'text-emerald-soft' : 'text-amber-400'}`} />
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-graphite-100">
                Google Gemini API Provider
              </span>
              <StatusBadge
                label={loading ? 'CHECKING' : isConfigured ? 'CONFIGURED' : 'UNCONFIGURED'}
                tone={isConfigured ? 'green' : 'amber'}
              />
            </div>
            {!loading && !isConfigured ? (
              <p className="text-xs text-graphite-400 mt-1">
                Set <code className="font-mono text-amber-300">GEMINI_API_KEY</code> in your root <code className="font-mono text-graphite-200">.env</code> file and restart the backend to enable live multimodal inference. Unconfigured runs are logged as failed rather than simulated.
              </p>
            ) : (
              <p className="text-xs text-graphite-400 mt-1">
                API key detected in environment. Ground-truth labels, severity, and expected answers are stripped from all model prompts.
              </p>
            )}
          </div>
        </div>
        <div className="text-xs font-mono text-graphite-400 shrink-0">
          {models.length} vision models available
        </div>
      </div>

      {error && (
        <div className="p-3.5 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Controls Column */}
        <div className="lg:col-span-5 space-y-5">
          <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-amber-400">
              <FlaskConical className="w-4 h-4" />
              <span>Inference Configuration</span>
            </div>

            <div>
              <label className="block text-xs font-mono text-graphite-300 mb-1">
                Gemini Vision Model
              </label>
              <select
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100"
              >
                {models.map((m) => (
                  <option key={m.model_name} value={m.model_name}>
                    {m.display_name} ({m.model_name})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-mono text-graphite-300 mb-1">
                Target Scenario ({scenarios.length} validated)
              </label>
              <select
                value={selectedScenarioId}
                onChange={(e) => setSelectedScenarioId(e.target.value)}
                className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100"
              >
                {scenarios.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id} — {s.machine_type}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-mono text-graphite-300 mb-1">
                Reasoning Task
              </label>
              <select
                value={selectedTaskId}
                onChange={(e) => setSelectedTaskId(e.target.value)}
                className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100"
              >
                {(scenarioDetail?.tasks || []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.id} [{t.task_type}]
                  </option>
                ))}
              </select>
            </div>

            {activeTask && (
              <div className="p-3 bg-graphite-850 border border-graphite-700 rounded text-xs text-graphite-200">
                <div className="font-mono text-[11px] text-amber-400 uppercase mb-1">
                  Prompt Sent to Model (Leak-Free)
                </div>
                {activeTask.question}
              </div>
            )}

            <label className="flex items-center gap-2 text-xs text-graphite-300 cursor-pointer">
              <input
                type="checkbox"
                checked={autoEvaluate}
                onChange={(e) => setAutoEvaluate(e.target.checked)}
                className="accent-amber-500"
              />
              <span>Automatically grade response in Evaluation Center</span>
            </label>

            <button
              type="button"
              onClick={handleSingleRun}
              disabled={runningSingle || runningBatch || !activeTask}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-amber-500 hover:bg-amber-400 disabled:opacity-60 text-graphite-950 font-mono text-xs font-semibold uppercase tracking-wider rounded"
            >
              {runningSingle ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              {runningSingle ? 'Running Inference...' : 'Run Single Task Inference'}
            </button>
          </div>

          {/* Batch Inference Panel */}
          <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-graphite-200">
              <Layers className="w-4 h-4 text-amber-400" />
              <span>Batch Benchmark Run</span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-mono text-graphite-300 mb-1">
                  Scenarios (1–30)
                </label>
                <input
                  type="number"
                  min={1}
                  max={30}
                  value={batchLimit}
                  onChange={(e) => setBatchLimit(Math.max(1, Math.min(30, Number(e.target.value) || 1)))}
                  className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100"
                />
              </div>
              <div>
                <label className="block text-xs font-mono text-graphite-300 mb-1">
                  Task Type Filter
                </label>
                <select
                  value={batchTaskType}
                  onChange={(e) => setBatchTaskType(e.target.value)}
                  className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100"
                >
                  <option value="fault_identification">fault_identification</option>
                  <option value="instrument_interpretation">instrument_interpretation</option>
                  <option value="evidence_grounding">evidence_grounding</option>
                  <option value="severity_assessment">severity_assessment</option>
                  <option value="multi_evidence_reasoning">multi_evidence_reasoning</option>
                </select>
              </div>
            </div>

            <button
              type="button"
              onClick={handleBatchRun}
              disabled={runningBatch || runningSingle || scenarios.length === 0}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 bg-graphite-800 hover:bg-graphite-700 border border-graphite-600 disabled:opacity-60 text-graphite-100 font-mono text-xs uppercase tracking-wider rounded"
            >
              {runningBatch ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5 text-amber-400" />}
              {runningBatch ? 'Running Batch...' : `Run Batch (${batchLimit} Scenarios)`}
            </button>
          </div>
        </div>

        {/* Visual Context, Latest Output & Run Log */}
        <div className="lg:col-span-7 space-y-5">
          {scenarioDetail && (
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="text-xs font-mono uppercase tracking-wider text-graphite-300 mb-3">
                Visual Inputs Submitted to Model ({scenarioDetail.evidences.length})
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {scenarioDetail.evidences.map((ev) => (
                  <div key={ev.id} className="border border-graphite-700 rounded overflow-hidden bg-graphite-950">
                    <img src={resolveAssetUrl(ev.relative_url)} alt={ev.title} className="w-full h-auto" />
                    <div className="px-2.5 py-1.5 text-[11px] font-mono flex justify-between text-graphite-300">
                      <span className="truncate">{ev.title}</span>
                      <span className="text-amber-400 shrink-0">{ev.id}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {latestSingle && (
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-graphite-300">
                  Latest Inference Run ({latestSingle.run.id})
                </span>
                <StatusBadge
                  label={latestSingle.run.execution_status}
                  tone={latestSingle.run.execution_status === 'completed' ? 'green' : 'red'}
                />
              </div>
              {latestSingle.run.error_message && (
                <div className="p-3 bg-crimson-muted/15 border border-crimson-muted/40 rounded text-xs font-mono text-crimson-soft">
                  {latestSingle.run.error_message}
                </div>
              )}
              {latestSingle.response && (
                <div className="p-3 bg-graphite-950 border border-graphite-700 rounded text-xs font-mono text-graphite-100 whitespace-pre-wrap">
                  {latestSingle.response.raw_response}
                </div>
              )}
              {latestSingle.evaluation && (
                <div className="text-xs font-mono text-emerald-soft">
                  Auto-evaluation: {latestSingle.evaluation.is_correct ? 'PASS' : 'FAIL'} (Score {(latestSingle.evaluation.score * 100).toFixed(0)}%) — {latestSingle.evaluation.feedback}
                </div>
              )}
            </div>
          )}

          {latestBatch && (
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-graphite-300">
                  Batch Summary ({latestBatch.model_name})
                </span>
                <StatusBadge
                  label={`${latestBatch.completed_count}/${latestBatch.requested_count} COMPLETED`}
                  tone={latestBatch.failed_count === 0 ? 'green' : 'amber'}
                />
              </div>
              <div className="text-xs font-mono text-graphite-400">
                Completed: {latestBatch.completed_count} · Failed: {latestBatch.failed_count}
              </div>
            </div>
          )}

          {/* Execution History */}
          <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
            <div className="text-xs font-mono uppercase tracking-wider text-graphite-300 mb-3">
              Inference Execution History ({runs.length})
            </div>
            {runs.length === 0 ? (
              <div className="text-xs font-mono text-graphite-400 py-6 text-center border border-dashed border-graphite-700 rounded">
                No model inference runs recorded yet.
              </div>
            ) : (
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {runs.map((r) => (
                  <div
                    key={r.id}
                    className="p-3 bg-graphite-850 border border-graphite-700 rounded space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {r.execution_status === 'completed' ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-soft" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-crimson-soft" />
                        )}
                        <span className="font-mono text-xs text-amber-400">{r.id}</span>
                        <StatusBadge
                          label={r.execution_status}
                          tone={r.execution_status === 'completed' ? 'green' : 'red'}
                        />
                        <span className="text-[11px] font-mono text-graphite-300">
                          {r.model_name}
                        </span>
                      </div>
                      <span className="text-[11px] font-mono text-graphite-400">
                        {r.latency_ms !== null ? `${r.latency_ms.toFixed(0)} ms` : '--'}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-graphite-400">
                      Task: {r.task_id}
                    </div>
                    {r.error_message && (
                      <div className="text-xs font-mono text-crimson-soft">{r.error_message}</div>
                    )}
                    {r.response && (
                      <div className="text-xs text-graphite-200 bg-graphite-900 border border-graphite-800 rounded p-2 font-mono line-clamp-3">
                        {r.response.raw_response}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
