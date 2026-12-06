import React from 'react';
import { Server, Shield } from 'lucide-react';
import type { HealthStatus } from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

export const SettingsPage: React.FC<{ health: HealthStatus | null }> = ({ health }) => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || '/api/v1 (Vite Proxy → :8000)';

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          System Settings & Diagnostics
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Local runtime environment, deterministic rule engine invariants, and API endpoints.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-amber-400">
            <Server className="w-4 h-4" />
            <span>Runtime Status</span>
          </div>
          <div className="space-y-2 text-xs font-mono">
            <div className="flex justify-between py-2 border-b border-graphite-800">
              <span className="text-graphite-400">Service</span>
              <span className="text-graphite-100">{health?.service ?? 'The Last Operator API'}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-graphite-800">
              <span className="text-graphite-400">API Endpoint</span>
              <span className="text-graphite-100">{apiBase}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-graphite-800">
              <span className="text-graphite-400">SQLite Connection</span>
              <StatusBadge
                label={health?.database_connected ? 'CONNECTED' : 'DISCONNECTED'}
                tone={health?.database_connected ? 'green' : 'red'}
              />
            </div>
            <div className="flex justify-between py-2 border-b border-graphite-800">
              <span className="text-graphite-400">Visual Output Storage</span>
              <StatusBadge
                label={health?.generated_dir_ready ? 'READY' : 'MISSING'}
                tone={health?.generated_dir_ready ? 'green' : 'red'}
              />
            </div>
            <div className="flex justify-between py-2">
              <span className="text-graphite-400">Dataset Export Directory</span>
              <StatusBadge
                label={health?.dataset_dir_ready ? 'READY' : 'MISSING'}
                tone={health?.dataset_dir_ready ? 'green' : 'red'}
              />
            </div>
          </div>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-emerald-soft">
            <Shield className="w-4 h-4" />
            <span>Benchmark Design Guarantees</span>
          </div>
          <ul className="space-y-2.5 text-xs text-graphite-300 leading-relaxed list-disc list-inside">
            <li>Zero external API dependencies or paid LLM calls required to generate or score tasks.</li>
            <li>Ground-truth labels, severity levels, and supporting evidence IDs are computed deterministically from physical rules.</li>
            <li>Controlled healthy baselines contain zero injected fault flags, warning lamps, or out-of-range readings.</li>
            <li>Invalid scenarios are flagged and excluded from default benchmark dataset exports.</li>
            <li>Evaluation metrics reflect only real user/model submissions stored in SQLite.</li>
          </ul>
        </div>
      </div>
    </div>
  );
};
