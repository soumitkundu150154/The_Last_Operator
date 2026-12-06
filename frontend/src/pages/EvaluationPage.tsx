import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Cpu, Loader2, Maximize2, Send, X } from 'lucide-react';
import { api, resolveAssetUrl } from '../services/api';
import type {
  EvaluationListResponse,
  EvaluationResult,
  ScenarioDetail,
  ScenarioSummary,
  VisualEvidence,
} from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

export const EvaluationPage: React.FC<{ onEvaluated: () => void }> = ({ onEvaluated }) => {
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('');
  const [scenarioDetail, setScenarioDetail] = useState<ScenarioDetail | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string>('');
  const [modelName, setModelName] = useState<string>('Baseline-VLM-Eval');
  const [responseText, setResponseText] = useState<string>('');

  const [loadingInitial, setLoadingInitial] = useState<boolean>(true);
  const [loadingScenario, setLoadingScenario] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [latestResult, setLatestResult] = useState<EvaluationResult | null>(null);
  const [evalData, setEvalData] = useState<EvaluationListResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [zoomedEvidence, setZoomedEvidence] = useState<VisualEvidence | null>(null);
  const [historyFilter, setHistoryFilter] = useState<'all' | 'failures' | 'false_positives' | 'inference' | 'manual'>('all');

  const loadAll = async () => {
    setLoadingInitial(true);
    setLoadError(null);
    try {
      const [scns, evals] = await Promise.all([
        api.listScenarios({ validation_status: 'valid' }),
        api.getEvaluationResults(),
      ]);
      setScenarios(scns);
      setEvalData(evals);
      if (scns.length > 0) {
        setSelectedScenarioId((prev) => prev || scns[0].id);
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Failed to load evaluation workspace');
    } finally {
      setLoadingInitial(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    if (!selectedScenarioId) return;
    let cancelled = false;
    setLoadingScenario(true);
    api
      .getScenarioDetail(selectedScenarioId)
      .then((det) => {
        if (cancelled) return;
        setScenarioDetail(det);
        if (det.tasks.length > 0) {
          setSelectedTaskId(det.tasks[0].id);
        } else {
          setSelectedTaskId('');
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : 'Failed to load scenario tasks');
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingScenario(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedScenarioId]);

  const activeTask = scenarioDetail?.tasks.find((t) => t.id === selectedTaskId) || null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedScenarioId || !selectedTaskId || !responseText.trim()) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const res = await api.submitEvaluation({
        model_name: modelName.trim() || 'Unnamed-Model',
        scenario_id: selectedScenarioId,
        task_id: selectedTaskId,
        submitted_response: responseText.trim(),
      });
      setLatestResult(res);
      const updated = await api.getEvaluationResults();
      setEvalData(updated);
      onEvaluated();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Evaluation submission failed');
    } finally {
      setSubmitting(false);
    }
  };

  const metrics = evalData?.metrics;
  const fmtMetric = (val: number | null | undefined) =>
    val === null || val === undefined ? 'N/A' : `${val.toFixed(1)}%`;

  const renderBreakdownSummary = (breakdown: Record<string, unknown>) => {
    const pills: { label: string; tone: 'neutral' | 'green' | 'red' | 'amber' }[] = [];
    if (typeof breakdown.fault_matched === 'boolean') {
      pills.push({
        label: `Fault: ${breakdown.fault_matched ? 'MATCH' : 'MISS'}`,
        tone: breakdown.fault_matched ? 'green' : 'red',
      });
    }
    if (typeof breakdown.severity_matched === 'boolean') {
      pills.push({
        label: `Severity: ${breakdown.severity_matched ? 'MATCH' : 'MISS'}`,
        tone: breakdown.severity_matched ? 'green' : 'amber',
      });
    }
    if (typeof breakdown.expected_severity === 'string' && typeof breakdown.severity_matched !== 'boolean') {
      const detected = Array.isArray(breakdown.detected_severities)
        ? (breakdown.detected_severities as string[]).join(', ') || 'none detected'
        : '--';
      pills.push({
        label: `Severity (${detected} vs ${breakdown.expected_severity})`,
        tone: detected === breakdown.expected_severity ? 'green' : 'red',
      });
    }
    if (typeof breakdown.verdict_correct === 'boolean') {
      pills.push({
        label: `Threshold: ${breakdown.verdict_correct ? 'CORRECT' : 'INCORRECT'}`,
        tone: breakdown.verdict_correct ? 'green' : 'red',
      });
    }
    if (typeof breakdown.category_matched === 'boolean') {
      pills.push({
        label: `Category: ${breakdown.category_matched ? 'MATCH' : 'MISS'}`,
        tone: breakdown.category_matched ? 'green' : 'red',
      });
    }
    return pills;
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          Model Evaluation
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Submit real model responses for individual validated scenario tasks and compare against deterministic ground truth.
        </p>
      </div>

      {loadError && (
        <div className="p-3.5 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft flex items-center justify-between gap-3">
          <span className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {loadError}
          </span>
          <button
            onClick={loadAll}
            className="px-2.5 py-1 bg-graphite-900 border border-graphite-700 rounded text-graphite-200"
          >
            Retry
          </button>
        </div>
      )}

      {/* Aggregate Benchmark Metrics (Real Submissions Only) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-7 gap-3">
        {[
          ['Overall Score', fmtMetric(metrics?.overall_benchmark_score)],
          ['Fault ID Acc', fmtMetric(metrics?.fault_identification_accuracy)],
          ['Instrument Acc', fmtMetric(metrics?.instrument_interpretation_accuracy)],
          ['Severity Acc', fmtMetric(metrics?.severity_accuracy)],
          ['Evidence Grounding', fmtMetric(metrics?.evidence_grounding_score)],
          ['Multi-Evidence', fmtMetric(metrics?.multi_evidence_reasoning_accuracy)],
          ['False Positive Rate', fmtMetric(metrics?.false_positive_rate)],
        ].map(([label, value]) => (
          <div key={label} className="bg-graphite-900 border border-graphite-700 rounded p-3">
            <div className="text-[11px] font-mono text-graphite-400 uppercase">{label}</div>
            <div className="text-lg font-mono font-semibold text-graphite-100 mt-1">
              {loadingInitial ? '...' : value}
            </div>
          </div>
        ))}
      </div>

      {/* Explicit State Banner: Empty / In Progress */}
      {!loadingInitial && !loadError && (!metrics || metrics.total_evaluations === 0) && (
        <div className="p-4 bg-graphite-900 border border-amber-500/35 rounded space-y-1.5">
          <div className="text-xs font-mono uppercase tracking-wider text-amber-400">
            No Evaluation Data Recorded Yet
          </div>
          <p className="text-xs text-graphite-300 leading-relaxed">
            No fabricated or placeholder scores are displayed. To record an evaluation, select a validated scenario and reasoning task below, inspect the supplied visual evidence, paste a model response, and click <strong className="text-graphite-100">Evaluate Against Ground Truth</strong>. Note: batch multi-scenario evaluation is not exposed by the current backend API, so tasks are evaluated individually.
          </p>
        </div>
      )}

      {submitting && (
        <div className="p-3.5 bg-graphite-900 border border-amber-500/40 rounded text-xs font-mono text-amber-300 flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" />
          Evaluation in progress — grading response against deterministic ground truth...
        </div>
      )}

      {/* Per-Model Performance Breakdown Table */}
      {metrics && metrics.per_model_breakdown.length > 0 && (
        <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-mono uppercase tracking-wider text-graphite-200">
              Per-Model Performance Breakdown ({metrics.per_model_breakdown.length} model{metrics.per_model_breakdown.length === 1 ? '' : 's'})
            </h2>
            <StatusBadge label={`${metrics.total_evaluations} total evals`} tone="amber" />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-graphite-700 text-graphite-400 uppercase">
                  <th className="py-2 pr-4">Model</th>
                  <th className="py-2 px-3">Evals</th>
                  <th className="py-2 px-3">Accuracy</th>
                  <th className="py-2 px-3">Overall Score</th>
                  <th className="py-2 px-3">Evidence Grounding</th>
                  <th className="py-2 pl-3">False Positive Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-graphite-800">
                {metrics.per_model_breakdown.map((row) => (
                  <tr key={row.model_name} className="text-graphite-200">
                    <td className="py-2.5 pr-4 text-amber-400 font-semibold">{row.model_name}</td>
                    <td className="py-2.5 px-3">{row.evaluations}</td>
                    <td className="py-2.5 px-3">{row.accuracy_pct.toFixed(1)}%</td>
                    <td className="py-2.5 px-3">{row.overall_score_pct.toFixed(1)}%</td>
                    <td className="py-2.5 px-3">{row.evidence_grounding_pct.toFixed(1)}%</td>
                    <td className="py-2.5 pl-3">
                      {row.false_positive_rate_pct === null
                        ? 'N/A (no healthy)'
                        : `${row.false_positive_rate_pct.toFixed(1)}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Submission Form */}
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-5 bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4"
        >
          <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-amber-400">
            <Cpu className="w-4 h-4" />
            <span>Submit Model Response</span>
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1">
              Model Identifier
            </label>
            <input
              type="text"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              required
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100 focus:outline-none focus:border-amber-500"
            />
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1">
              Validated Scenario ({scenarios.length})
            </label>
            <select
              value={selectedScenarioId}
              onChange={(e) => setSelectedScenarioId(e.target.value)}
              disabled={loadingInitial || scenarios.length === 0}
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100 disabled:opacity-50"
            >
              {scenarios.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} — {s.machine_type} ({s.fault_type})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1">
              Reasoning Task {loadingScenario ? '(Loading...)' : ''}
            </label>
            <select
              value={selectedTaskId}
              onChange={(e) => setSelectedTaskId(e.target.value)}
              disabled={loadingScenario || !scenarioDetail}
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100 disabled:opacity-50"
            >
              {(scenarioDetail?.tasks || []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.id} [{t.task_type}]
                </option>
              ))}
            </select>
          </div>

          {activeTask && (
            <div className="p-3 bg-graphite-850 border border-graphite-700 rounded space-y-1.5">
              <div className="flex items-center justify-between text-[11px] font-mono text-amber-400 uppercase">
                <span>Task Prompt ({activeTask.task_type})</span>
                <span className="text-graphite-400">{activeTask.difficulty}</span>
              </div>
              <p className="text-sm text-graphite-100">{activeTask.question}</p>
            </div>
          )}

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1">
              Paste Model Output
            </label>
            <textarea
              rows={5}
              value={responseText}
              onChange={(e) => setResponseText(e.target.value)}
              placeholder="Paste the model's diagnosis, threshold assessment, severity, and cited visual evidence IDs..."
              required
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm text-graphite-100 focus:outline-none focus:border-amber-500"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !activeTask}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-amber-500 hover:bg-amber-400 disabled:opacity-60 text-graphite-950 font-mono text-xs font-semibold uppercase tracking-wider rounded"
          >
            {submitting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
            {submitting ? 'Evaluating...' : 'Evaluate Against Ground Truth'}
          </button>

          {submitError && (
            <div className="p-3 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft">
              Evaluation error: {submitError}
            </div>
          )}
        </form>

        {/* Visual Context + Latest Result + History */}
        <div className="lg:col-span-7 space-y-5">
          {scenarioDetail && (
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-mono uppercase tracking-wider text-graphite-300">
                  Supplied Visual Evidence ({scenarioDetail.evidences.length})
                </span>
                <span className="text-[11px] font-mono text-graphite-400">
                  Click image to enlarge
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {scenarioDetail.evidences.map((ev) => (
                  <div
                    key={ev.id}
                    className="border border-graphite-700 hover:border-amber-500/50 rounded overflow-hidden bg-graphite-950 group"
                  >
                    <button
                      type="button"
                      onClick={() => setZoomedEvidence(ev)}
                      className="w-full block relative text-left"
                    >
                      <img
                        src={resolveAssetUrl(ev.relative_url)}
                        alt={ev.title}
                        className="w-full h-auto block border-b border-graphite-700"
                      />
                      <span className="absolute top-2 right-2 p-1 rounded bg-graphite-950/85 border border-graphite-700 text-graphite-300 group-hover:text-amber-400">
                        <Maximize2 className="w-3 h-3" />
                      </span>
                    </button>
                    <div className="px-2.5 py-1.5 text-[11px] font-mono flex justify-between gap-2 text-graphite-300">
                      <span className="truncate">{ev.title}</span>
                      <span className="text-amber-400 shrink-0">{ev.id}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {latestResult && (
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-graphite-300 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-soft" />
                  Latest Evaluation Result ({latestResult.id})
                </span>
                <StatusBadge
                  label={latestResult.is_correct ? 'CORRECT' : 'INCORRECT'}
                  tone={latestResult.is_correct ? 'green' : 'red'}
                />
              </div>
              <div className="text-sm text-graphite-100">{latestResult.feedback}</div>
              <div className="flex flex-wrap gap-2">
                {renderBreakdownSummary(latestResult.breakdown).map((p) => (
                  <StatusBadge key={p.label} label={p.label} tone={p.tone} />
                ))}
                <StatusBadge
                  label={`Evidence: ${(latestResult.evidence_grounding_score * 100).toFixed(0)}%`}
                  tone={latestResult.evidence_grounding_score >= 0.66 ? 'green' : 'neutral'}
                />
              </div>
              <div className="text-xs font-mono text-graphite-400 flex flex-wrap gap-4">
                <span>Score: {(latestResult.score * 100).toFixed(1)}%</span>
                <span>Matched EV: {latestResult.matched_evidence_ids.join(', ') || 'None'}</span>
                <span>Missing EV: {latestResult.missing_evidence_ids.join(', ') || 'None'}</span>
                <span>False Positive: {latestResult.false_positive ? 'YES' : 'NO'}</span>
              </div>
              {typeof latestResult.breakdown.scoring_limitation === 'string' && (
                <div className="p-2.5 bg-graphite-850 border border-amber-500/30 rounded text-xs font-mono text-amber-300">
                  Scoring note: {latestResult.breakdown.scoring_limitation}
                </div>
              )}
            </div>
          )}

          {/* Evaluation History Table with Failure Analysis Filters */}
          <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div className="text-xs font-mono uppercase tracking-wider text-graphite-300">
                Failure Analysis & Evaluation History ({evalData?.results.length ?? 0})
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(
                  [
                    ['all', 'All'],
                    ['failures', 'Failures'],
                    ['false_positives', 'False Positives'],
                    ['inference', 'AI Model'],
                    ['manual', 'Manual'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setHistoryFilter(key)}
                    className={`px-2.5 py-1 text-[11px] font-mono rounded border ${
                      historyFilter === key
                        ? 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                        : 'bg-graphite-850 border-graphite-700 text-graphite-400 hover:text-graphite-200'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            {evalData && evalData.results.length > 0 ? (
              <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
                {evalData.results
                  .filter((r) => {
                    if (historyFilter === 'failures') return !r.is_correct;
                    if (historyFilter === 'false_positives') return r.false_positive;
                    if (historyFilter === 'inference') return r.submission_source === 'model_inference';
                    if (historyFilter === 'manual') return (r.submission_source || 'manual') === 'manual';
                    return true;
                  })
                  .map((r) => (
                  <div
                    key={r.id}
                    className="p-3.5 bg-graphite-850 border border-graphite-700 rounded space-y-2"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-amber-400 font-semibold">
                          {r.model_name}
                        </span>
                        <StatusBadge
                          label={r.submission_source === 'model_inference' ? 'AI MODEL' : 'MANUAL'}
                          tone={r.submission_source === 'model_inference' ? 'amber' : 'neutral'}
                        />
                        <StatusBadge
                          label={r.is_correct ? 'PASS' : 'FAIL'}
                          tone={r.is_correct ? 'green' : 'red'}
                        />
                        {r.false_positive && <StatusBadge label="FALSE POSITIVE" tone="red" />}
                        <span className="text-[11px] font-mono text-graphite-400">
                          {r.task_id} ({r.task_type})
                        </span>
                      </div>
                      <div className="text-xs font-mono text-graphite-100 shrink-0">
                        Score {(r.score * 100).toFixed(0)}% · EV {(r.evidence_grounding_score * 100).toFixed(0)}%
                      </div>
                    </div>

                    <div className="text-xs text-graphite-300 bg-graphite-900 border border-graphite-800 rounded p-2 font-mono break-words">
                      &ldquo;{r.submitted_response}&rdquo;
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs text-graphite-400">{r.feedback}</span>
                      <div className="flex flex-wrap gap-1.5">
                        {renderBreakdownSummary(r.breakdown).map((p) => (
                          <StatusBadge key={p.label} label={p.label} tone={p.tone} />
                        ))}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs font-mono text-graphite-400 py-6 text-center border border-dashed border-graphite-700 rounded">
                No evaluation records yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Enlarged Image Modal */}
      {zoomedEvidence && (
        <div
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setZoomedEvidence(null)}
          role="dialog"
          aria-modal="true"
        >
          <div
            className="bg-graphite-900 border border-graphite-700 rounded max-w-4xl w-full overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-4 py-3 border-b border-graphite-700 flex items-center justify-between">
              <div className="text-sm font-mono text-amber-400">
                {zoomedEvidence.id} — <span className="text-graphite-100">{zoomedEvidence.title}</span>
              </div>
              <button
                type="button"
                onClick={() => setZoomedEvidence(null)}
                className="p-1.5 rounded border border-graphite-700 text-graphite-300 hover:text-amber-400"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-4 bg-graphite-950 flex justify-center">
              <img
                src={resolveAssetUrl(zoomedEvidence.relative_url)}
                alt={zoomedEvidence.title}
                className="max-w-full max-h-[75vh] object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
