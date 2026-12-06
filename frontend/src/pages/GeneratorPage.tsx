import React, { useState } from 'react';
import { Factory, Play, Sparkles } from 'lucide-react';
import { api } from '../services/api';
import type {
  DifficultyType,
  DomainType,
  GenerateScenarioResponse,
} from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

interface GeneratorPageProps {
  onGenerated: () => void;
  onInspectScenario: (scenarioId: string) => void;
}

const DOMAIN_FAULTS: Record<string, string[]> = {
  '': [],
  component_deterioration: [
    'worn_gear',
    'damaged_bearing',
    'surface_crack',
    'shaft_misalignment',
    'healthy_normal',
  ],
  instrument_interpretation: [
    'abnormal_pressure',
    'excessive_temperature',
    'warning_indicator_activation',
    'normal_instrument_conditions',
  ],
  maintenance_reasoning: [
    'gearbox_wear_overheat',
    'bearing_seizure_risk',
    'pressure_seal_failure',
    'alignment_vibration_fault',
    'healthy_normal',
  ],
};

export const GeneratorPage: React.FC<GeneratorPageProps> = ({
  onGenerated,
  onInspectScenario,
}) => {
  const [domain, setDomain] = useState<string>('');
  const [faultType, setFaultType] = useState<string>('');
  const [difficulty, setDifficulty] = useState<string>('');
  const [quantity, setQuantity] = useState<number>(6);
  const [seed, setSeed] = useState<number>(4200);
  const [includeHealthy, setIncludeHealthy] = useState<boolean>(true);
  const [autoValidate, setAutoValidate] = useState<boolean>(true);
  const [clearExisting, setClearExisting] = useState<boolean>(false);

  const [running, setRunning] = useState<boolean>(false);
  const [progressMsg, setProgressMsg] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GenerateScenarioResponse | null>(null);

  const availableFaults = DOMAIN_FAULTS[domain] || [];

  const handleDomainChange = (nextDomain: string) => {
    setDomain(nextDomain);
    setFaultType('');
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    setProgressMsg('Synthesizing scenarios, visual evidence, ground truth, and validation...');
    try {
      const res = await api.generateScenarios({
        domain: (domain || null) as DomainType | null,
        fault_type: faultType || null,
        difficulty: (difficulty || null) as DifficultyType | null,
        quantity,
        seed,
        include_healthy: includeHealthy,
        auto_validate: autoValidate,
        clear_existing: clearExisting,
      });
      setResult(res);
      setProgressMsg(
        `Completed: ${res.generated_count} scenario(s) generated (${res.valid_count} valid).`
      );
      onGenerated();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Generation failed');
      setProgressMsg('');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          Scenario Generator
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Deterministically synthesize industrial machine scenarios, visual evidence plates, and independent ground truth.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handleGenerate}
          className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4"
        >
          <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-amber-400">
            <Factory className="w-4 h-4" />
            <span>Task Factory Parameters</span>
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1.5">
              Domain
            </label>
            <select
              value={domain}
              onChange={(e) => handleDomainChange(e.target.value)}
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm text-graphite-100 focus:outline-none focus:border-amber-500"
            >
              <option value="">Mixed (All 3 Domains)</option>
              <option value="component_deterioration">Component Deterioration</option>
              <option value="instrument_interpretation">Instrument Interpretation</option>
              <option value="maintenance_reasoning">Maintenance Reasoning</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1.5">
              Fault Class
            </label>
            <select
              value={faultType}
              onChange={(e) => setFaultType(e.target.value)}
              disabled={!domain}
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm text-graphite-100 disabled:opacity-50 focus:outline-none focus:border-amber-500"
            >
              <option value="">{domain ? 'Balanced Across Domain Faults' : 'Select a domain to pin fault'}</option>
              {availableFaults.map((f) => (
                <option key={f} value={f}>
                  {f.replace(/_/g, ' ')}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-mono text-graphite-300 mb-1.5">
                Difficulty
              </label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm text-graphite-100 focus:outline-none focus:border-amber-500"
              >
                <option value="">Mixed</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-mono text-graphite-300 mb-1.5">
                Quantity (1–50)
              </label>
              <input
                type="number"
                min={1}
                max={50}
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, Math.min(50, Number(e.target.value) || 1)))}
                className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100 focus:outline-none focus:border-amber-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-mono text-graphite-300 mb-1.5">
              Deterministic Random Seed
            </label>
            <input
              type="number"
              min={0}
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 0)}
              className="w-full bg-graphite-950 border border-graphite-700 rounded px-3 py-2 text-sm font-mono text-graphite-100 focus:outline-none focus:border-amber-500"
            />
          </div>

          <div className="space-y-2 pt-1 text-xs text-graphite-300">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeHealthy}
                onChange={(e) => setIncludeHealthy(e.target.checked)}
                className="accent-amber-500"
              />
              <span>Include controlled healthy baseline cases</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoValidate}
                onChange={(e) => setAutoValidate(e.target.checked)}
                className="accent-amber-500"
              />
              <span>Run validation suite immediately after generation</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-graphite-400">
              <input
                type="checkbox"
                checked={clearExisting}
                onChange={(e) => setClearExisting(e.target.checked)}
                className="accent-amber-500"
              />
              <span>Replace existing dataset before generating</span>
            </label>
          </div>

          <button
            type="submit"
            disabled={running}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-amber-500 hover:bg-amber-400 disabled:opacity-60 text-graphite-950 font-mono text-xs font-semibold uppercase tracking-wider rounded transition-colors"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Synthesizing...' : 'Generate Benchmark Batch'}
          </button>

          {progressMsg && (
            <div className="p-3 bg-graphite-850 border border-graphite-700 rounded text-xs font-mono text-emerald-soft">
              {progressMsg}
            </div>
          )}

          {error && (
            <div className="p-3 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft">
              {error}
            </div>
          )}
        </form>

        <div className="lg:col-span-2 bg-graphite-900 border border-graphite-700 rounded p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-sm font-mono uppercase tracking-wider text-graphite-200">
              <Sparkles className="w-4 h-4 text-amber-400" />
              <span>Generation Output</span>
            </div>
            {result && (
              <StatusBadge
                label={`${result.valid_count}/${result.generated_count} VALIDATED`}
                tone={result.invalid_count === 0 ? 'green' : 'amber'}
              />
            )}
          </div>

          {!result ? (
            <div className="py-16 text-center text-sm text-graphite-400 font-mono">
              Configure parameters on the left and run the factory to inspect newly generated scenarios.
            </div>
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {result.scenarios.map((scn) => (
                <div
                  key={scn.id}
                  className="p-3.5 bg-graphite-850 border border-graphite-700 rounded flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-amber-400 font-semibold">
                        {scn.id}
                      </span>
                      <StatusBadge
                        label={scn.validation_status}
                        tone={scn.validation_status === 'valid' ? 'green' : 'red'}
                      />
                      <StatusBadge
                        label={scn.difficulty}
                        tone={scn.difficulty === 'hard' ? 'amber' : 'neutral'}
                      />
                    </div>
                    <div className="text-sm text-graphite-100 mt-1">
                      {scn.machine_type} —{' '}
                      <span className="font-mono text-xs text-graphite-300">
                        {scn.fault_type} ({scn.fault_severity})
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-graphite-400 mt-0.5">
                      Domain: {scn.domain} · {scn.evidence_count} visuals · {scn.task_count} tasks · Seed {scn.seed}
                    </div>
                  </div>
                  <button
                    onClick={() => onInspectScenario(scn.id)}
                    className="px-3 py-1.5 text-xs font-mono border border-graphite-600 hover:border-amber-500 text-graphite-200 hover:text-amber-400 rounded shrink-0"
                  >
                    Inspect →
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
