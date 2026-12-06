import React, { useEffect, useState } from 'react';
import { CheckCircle2, Play, ShieldCheck, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { ValidationReport } from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

export const ValidationPage: React.FC<{ onValidated: () => void }> = ({ onValidated }) => {
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .getValidationReport()
      .then((rep) => {
        setReport(rep);
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Failed to load latest validation report');
      })
      .finally(() => setLoading(false));
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const rep = await api.runValidation();
      setReport(rep);
      onValidated();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validation run failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
            Validation Center
          </h1>
          <p className="text-sm text-graphite-400 mt-0.5">
            Verify scenario integrity, visual file presence, deterministic ground-truth consistency, and healthy purity.
          </p>
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center gap-2 px-4 py-2 bg-amber-500 hover:bg-amber-400 disabled:opacity-60 text-graphite-950 font-mono text-xs font-semibold uppercase tracking-wider rounded"
        >
          <Play className="w-3.5 h-3.5" />
          {running ? 'Validating...' : 'Run Full Validation'}
        </button>
      </div>

      {error && (
        <div className="p-3 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft">
          {error}
        </div>
      )}

      {loading ? (
        <div className="p-8 bg-graphite-900 border border-graphite-700 rounded text-sm font-mono text-graphite-400">
          Loading latest validation report...
        </div>
      ) : !report ? (
        <div className="p-8 bg-graphite-900 border border-graphite-700 rounded text-sm font-mono text-graphite-400">
          No validation report available yet. Click &ldquo;Run Full Validation&rdquo; to audit the dataset.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="text-xs font-mono text-graphite-400 uppercase">Total Samples</div>
              <div className="text-2xl font-mono font-semibold text-graphite-100 mt-1">
                {report.total_samples}
              </div>
            </div>
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="text-xs font-mono text-graphite-400 uppercase">Valid Samples</div>
              <div className="text-2xl font-mono font-semibold text-emerald-soft mt-1">
                {report.valid_samples}
              </div>
            </div>
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="text-xs font-mono text-graphite-400 uppercase">Invalid Samples</div>
              <div
                className={`text-2xl font-mono font-semibold mt-1 ${
                  report.invalid_samples > 0 ? 'text-crimson-soft' : 'text-graphite-100'
                }`}
              >
                {report.invalid_samples}
              </div>
            </div>
            <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
              <div className="text-xs font-mono text-graphite-400 uppercase">Pass Rate</div>
              <div className="text-2xl font-mono font-semibold text-amber-400 mt-1">
                {(report.summary.pass_rate_pct ?? 0).toFixed(1)}%
              </div>
            </div>
          </div>

          <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-graphite-200">
                <ShieldCheck className="w-4 h-4 text-emerald-soft" />
                <span>Report {report.id}</span>
              </div>
              <span className="text-xs font-mono text-graphite-400">
                Executed {new Date(report.created_at).toLocaleString()}
              </span>
            </div>

            <div>
              <div className="text-xs font-mono text-graphite-400 uppercase mb-2">
                Automated Checks Enforced
              </div>
              <div className="flex flex-wrap gap-2">
                {(report.summary.checks_executed || []).map((chk) => (
                  <StatusBadge key={chk} label={chk} tone="green" />
                ))}
              </div>
            </div>

            {report.errors_by_scenario.length === 0 ? (
              <div className="p-4 bg-emerald-muted/10 border border-emerald-muted/30 rounded flex items-center gap-3 text-sm text-emerald-soft">
                <CheckCircle2 className="w-5 h-5 shrink-0" />
                <span>
                  All {report.total_samples} benchmark scenarios passed integrity, visual artifact, ground-truth consistency, and healthy baseline checks.
                </span>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="text-xs font-mono uppercase text-crimson-soft">
                  Failed Samples ({report.errors_by_scenario.length})
                </div>
                {report.errors_by_scenario.map((entry) => (
                  <div
                    key={entry.scenario_id}
                    className="p-4 bg-crimson-muted/10 border border-crimson-muted/40 rounded space-y-1.5"
                  >
                    <div className="flex items-center gap-2">
                      <XCircle className="w-4 h-4 text-crimson-soft" />
                      <span className="font-mono text-xs text-graphite-100 font-semibold">
                        {entry.scenario_id}
                      </span>
                      <StatusBadge label={entry.domain} />
                      <StatusBadge label={entry.fault_type} tone="red" />
                    </div>
                    <ul className="list-disc list-inside text-xs text-crimson-soft space-y-0.5">
                      {entry.errors.map((err, i) => (
                        <li key={i}>{err}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
