import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, CheckCircle2, Layers, RefreshCw, ShieldAlert } from 'lucide-react';
import type { DashboardStats } from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

interface OverviewPageProps {
  stats: DashboardStats | null;
  loading: boolean;
  onRefresh: () => void;
  onNavigate: (section: 'generator' | 'explorer' | 'validation' | 'evaluation') => void;
}

const CHART_TOOLTIP_STYLE = {
  backgroundColor: '#161a21',
  border: '1px solid #2a313e',
  borderRadius: '4px',
  fontSize: '12px',
  color: '#e2e6ed',
};

export const OverviewPage: React.FC<OverviewPageProps> = ({
  stats,
  loading,
  onRefresh,
  onNavigate,
}) => {
  if (loading && !stats) {
    return (
      <div className="p-8 border border-graphite-700 bg-graphite-900 rounded text-sm font-mono text-graphite-400">
        Loading benchmark telemetry...
      </div>
    );
  }

  const s = stats;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
            Benchmark Overview
          </h1>
          <p className="text-sm text-graphite-400 mt-0.5">
            Live state of generated scenarios, deterministic ground truth, and validation health.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onRefresh}
            className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-mono border border-graphite-700 bg-graphite-900 hover:bg-graphite-800 rounded text-graphite-300"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
          <button
            onClick={() => onNavigate('generator')}
            className="inline-flex items-center gap-2 px-3.5 py-1.5 text-xs font-mono font-medium bg-amber-500 hover:bg-amber-400 text-graphite-950 rounded"
          >
            + Generate Scenarios
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
          <div className="flex items-center justify-between text-xs font-mono text-graphite-400 uppercase">
            <span>Total Scenarios</span>
            <Layers className="w-4 h-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-mono font-semibold tabular-nums text-graphite-100">
            {s?.total_scenarios ?? 0}
          </div>
          <div className="mt-1 text-xs text-graphite-400 font-mono">
            {s?.healthy_count ?? 0} healthy / {s?.faulty_count ?? 0} faulty
          </div>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
          <div className="flex items-center justify-between text-xs font-mono text-graphite-400 uppercase">
            <span>Validated Scenarios</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-soft" />
          </div>
          <div className="mt-2 text-2xl font-mono font-semibold tabular-nums text-emerald-soft">
            {s?.validated_scenarios ?? 0}
          </div>
          <div className="mt-1 text-xs text-graphite-400 font-mono">
            {s?.invalid_scenarios ?? 0} invalid / {s?.pending_scenarios ?? 0} pending
          </div>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
          <div className="flex items-center justify-between text-xs font-mono text-graphite-400 uppercase">
            <span>Dataset Health</span>
            <ShieldAlert className="w-4 h-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-mono font-semibold tabular-nums text-graphite-100">
            {s ? `${s.dataset_health_pct.toFixed(1)}%` : '0.0%'}
          </div>
          <div className="mt-2 w-full h-1.5 bg-graphite-800 rounded overflow-hidden">
            <div
              className="h-full bg-emerald-soft"
              style={{ width: `${Math.min(100, s?.dataset_health_pct ?? 0)}%` }}
            />
          </div>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-4">
          <div className="flex items-center justify-between text-xs font-mono text-graphite-400 uppercase">
            <span>Tasks & Visuals</span>
            <Activity className="w-4 h-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-mono font-semibold tabular-nums text-graphite-100">
            {s?.total_tasks ?? 0}{' '}
            <span className="text-sm text-graphite-400 font-normal">tasks</span>
          </div>
          <div className="mt-1 text-xs text-graphite-400 font-mono">
            {s?.total_visuals ?? 0} visuals / {s?.total_evaluations ?? 0} evals / {s?.completed_runs_count ?? 0} AI runs ({s?.configured_models_count ?? 0} models ready)
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-graphite-900 border border-graphite-700 rounded p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-mono uppercase tracking-wider text-graphite-200">
              Fault Distribution
            </h2>
            <StatusBadge label={`${s?.fault_distribution.length ?? 0} classes`} />
          </div>
          <div className="h-72">
            {s && s.fault_distribution.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={s.fault_distribution}
                  layout="vertical"
                  margin={{ top: 4, right: 20, left: 20, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a313e" horizontal={false} />
                  <XAxis type="number" stroke="#7f8b9d" fontSize={11} allowDecimals={false} />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={150}
                    stroke="#a7b1c0"
                    fontSize={11}
                  />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Bar dataKey="count" radius={[0, 3, 3, 0]}>
                    {s.fault_distribution.map((entry, idx) => (
                      <Cell
                        key={entry.key}
                        fill={
                          entry.key.includes('healthy') || entry.key.includes('normal')
                            ? '#3ba175'
                            : idx % 2 === 0
                              ? '#f59e0b'
                              : '#d97706'
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs font-mono text-graphite-400">
                No scenario data available.
              </div>
            )}
          </div>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-mono uppercase tracking-wider text-graphite-200">
              Difficulty & Domain Breakdown
            </h2>
            <StatusBadge label="3 Domains" tone="amber" />
          </div>
          <div className="h-72">
            {s && s.difficulty_distribution.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={s.difficulty_distribution}
                  margin={{ top: 10, right: 20, left: 0, bottom: 10 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a313e" vertical={false} />
                  <XAxis dataKey="name" stroke="#a7b1c0" fontSize={12} />
                  <YAxis stroke="#7f8b9d" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Bar dataKey="count" fill="#f59e0b" radius={[3, 3, 0, 0]} barSize={48} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs font-mono text-graphite-400">
                No difficulty metrics yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Domain summary + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-graphite-900 border border-graphite-700 rounded p-5">
          <h2 className="text-sm font-mono uppercase tracking-wider text-graphite-200 mb-4">
            Domain Coverage
          </h2>
          <div className="space-y-3">
            {(s?.domain_distribution ?? []).map((dom) => (
              <div
                key={dom.key}
                className="flex items-center justify-between p-3 bg-graphite-850 border border-graphite-700 rounded"
              >
                <div>
                  <div className="text-sm font-medium text-graphite-100">{dom.name}</div>
                  <div className="text-[11px] font-mono text-graphite-400">{dom.key}</div>
                </div>
                <span className="text-lg font-mono font-semibold text-amber-400">
                  {dom.count}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-2 bg-graphite-900 border border-graphite-700 rounded p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-mono uppercase tracking-wider text-graphite-200">
              Recent Generation & Validation Activity
            </h2>
            <button
              onClick={() => onNavigate('explorer')}
              className="text-xs font-mono text-amber-400 hover:underline"
            >
              Open Explorer →
            </button>
          </div>
          {s && s.recent_activity.length > 0 ? (
            <div className="divide-y divide-graphite-800">
              {s.recent_activity.map((log) => (
                <div key={log.id} className="py-2.5 flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        label={log.event_type}
                        tone={
                          log.event_type === 'validation_run'
                            ? 'green'
                            : log.event_type === 'model_evaluation'
                              ? 'amber'
                              : 'neutral'
                        }
                      />
                      <span className="text-sm text-graphite-200 truncate">{log.message}</span>
                    </div>
                  </div>
                  <span className="text-[11px] font-mono text-graphite-400 shrink-0">
                    {log.created_at ? new Date(log.created_at).toLocaleTimeString() : ''}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs font-mono text-graphite-400 py-8 text-center">
              No activity recorded yet.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
