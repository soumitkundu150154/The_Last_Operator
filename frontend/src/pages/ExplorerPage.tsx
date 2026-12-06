import React, { useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Maximize2,
  RotateCcw,
  Search,
  X,
} from 'lucide-react';
import { api, resolveAssetUrl } from '../services/api';
import type { ScenarioDetail, ScenarioSummary, VisualEvidence } from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

interface ExplorerPageProps {
  initialScenarioId?: string | null;
}

export const ExplorerPage: React.FC<ExplorerPageProps> = ({ initialScenarioId }) => {
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(initialScenarioId || null);
  const [detail, setDetail] = useState<ScenarioDetail | null>(null);
  const [search, setSearch] = useState('');
  const [domainFilter, setDomainFilter] = useState('');
  const [difficultyFilter, setDifficultyFilter] = useState('');
  const [faultFilter, setFaultFilter] = useState('');
  const [splitFilter, setSplitFilter] = useState('');
  const [revealTruth, setRevealTruth] = useState<boolean>(false);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  const [loadingDetail, setLoadingDetail] = useState<boolean>(false);
  const [listError, setListError] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [inspectedEvidence, setInspectedEvidence] = useState<VisualEvidence | null>(null);

  const loadList = async (overrides?: {
    search?: string;
    domain?: string;
    difficulty?: string;
    fault?: string;
    split?: string;
  }) => {
    setLoadingList(true);
    setListError(null);
    const qSearch = overrides?.search !== undefined ? overrides.search : search;
    const qDomain = overrides?.domain !== undefined ? overrides.domain : domainFilter;
    const qDifficulty = overrides?.difficulty !== undefined ? overrides.difficulty : difficultyFilter;
    const qFault = overrides?.fault !== undefined ? overrides.fault : faultFilter;
    const qSplit = overrides?.split !== undefined ? overrides.split : splitFilter;

    try {
      const data = await api.listScenarios({
        search: qSearch.trim() || undefined,
        domain: qDomain || undefined,
        difficulty: qDifficulty || undefined,
        fault_type: qFault || undefined,
        split: qSplit || undefined,
      });
      setScenarios(data);
      if (initialScenarioId && data.some((d) => d.id === initialScenarioId)) {
        setSelectedId(initialScenarioId);
      } else if (data.length > 0 && (!selectedId || !data.some((d) => d.id === selectedId))) {
        setSelectedId(data[0].id);
      } else if (data.length === 0) {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (err) {
      setListError(err instanceof Error ? err.message : 'Failed to load scenario list');
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadList();
  }, [domainFilter, difficultyFilter, faultFilter, splitFilter]);

  useEffect(() => {
    if (initialScenarioId) {
      setSelectedId(initialScenarioId);
    }
  }, [initialScenarioId]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    setLoadingDetail(true);
    setDetailError(null);
    setRevealTruth(false);
    setInspectedEvidence(null);

    api
      .getScenarioDetail(selectedId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setDetailError(err instanceof Error ? err.message : 'Failed to load scenario details');
          setDetail(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  useEffect(() => {
    if (!inspectedEvidence) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setInspectedEvidence(null);
      } else if (e.key === 'ArrowRight' && detail) {
        const idx = detail.evidences.findIndex((ev) => ev.id === inspectedEvidence.id);
        if (idx >= 0 && idx < detail.evidences.length - 1) {
          setInspectedEvidence(detail.evidences[idx + 1]);
        }
      } else if (e.key === 'ArrowLeft' && detail) {
        const idx = detail.evidences.findIndex((ev) => ev.id === inspectedEvidence.id);
        if (idx > 0) {
          setInspectedEvidence(detail.evidences[idx - 1]);
        }
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [inspectedEvidence, detail]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadList();
  };

  const handleResetFilters = () => {
    setSearch('');
    setDomainFilter('');
    setFaultFilter('');
    setDifficultyFilter('');
    setSplitFilter('');
    loadList({ search: '', domain: '', fault: '', difficulty: '', split: '' });
  };

  const hasActiveFilters = Boolean(search || domainFilter || faultFilter || difficultyFilter || splitFilter);

  const comp = (detail?.component_metrics || {}) as Record<string, unknown>;
  const cfg = (detail?.machine_configuration || {}) as Record<string, unknown>;
  const subsystems = Array.isArray(cfg.subsystems) ? (cfg.subsystems as string[]) : [];
  const activeLamps = (detail?.instrument_readings.warning_lamps || []).filter((l) => l.active);

  const inspectedIndex =
    inspectedEvidence && detail
      ? detail.evidences.findIndex((ev) => ev.id === inspectedEvidence.id)
      : -1;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          Dataset Explorer
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Inspect synthetic visual evidence, machine configurations, component telemetry, generated tasks, and ground truth.
        </p>
      </div>

      {/* Filters & Visible Search */}
      <form
        onSubmit={handleSearchSubmit}
        className="bg-graphite-900 border border-graphite-700 rounded p-3.5 space-y-3"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <div className="lg:col-span-2 relative flex gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-graphite-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search ID, machine, fault..."
                aria-label="Search scenarios"
                className="w-full bg-graphite-950 border border-graphite-700 rounded pl-9 pr-3 py-1.5 text-sm text-graphite-100 focus:outline-none focus:border-amber-500"
              />
            </div>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-mono font-semibold bg-amber-500 hover:bg-amber-400 text-graphite-950 rounded shrink-0"
            >
              <Search className="w-3.5 h-3.5" />
              Search
            </button>
          </div>

          <select
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            aria-label="Filter by domain"
            className="bg-graphite-950 border border-graphite-700 rounded px-3 py-1.5 text-sm text-graphite-100"
          >
            <option value="">All Domains</option>
            <option value="component_deterioration">Component Deterioration</option>
            <option value="instrument_interpretation">Instrument Interpretation</option>
            <option value="maintenance_reasoning">Maintenance Reasoning</option>
          </select>

          <select
            value={faultFilter}
            onChange={(e) => setFaultFilter(e.target.value)}
            aria-label="Filter by fault type"
            className="bg-graphite-950 border border-graphite-700 rounded px-3 py-1.5 text-sm text-graphite-100"
          >
            <option value="">All Fault Types</option>
            <option value="worn_gear">worn_gear</option>
            <option value="damaged_bearing">damaged_bearing</option>
            <option value="surface_crack">surface_crack</option>
            <option value="shaft_misalignment">shaft_misalignment</option>
            <option value="abnormal_pressure">abnormal_pressure</option>
            <option value="excessive_temperature">excessive_temperature</option>
            <option value="warning_indicator_activation">warning_indicator_activation</option>
            <option value="gearbox_wear_overheat">gearbox_wear_overheat</option>
            <option value="bearing_seizure_risk">bearing_seizure_risk</option>
            <option value="pressure_seal_failure">pressure_seal_failure</option>
            <option value="alignment_vibration_fault">alignment_vibration_fault</option>
            <option value="healthy_normal">healthy_normal</option>
            <option value="normal_instrument_conditions">normal_instrument_conditions</option>
          </select>

          <div className="flex gap-2 lg:col-span-2">
            <select
              value={difficultyFilter}
              onChange={(e) => setDifficultyFilter(e.target.value)}
              aria-label="Filter by difficulty"
              className="flex-1 bg-graphite-950 border border-graphite-700 rounded px-3 py-1.5 text-sm text-graphite-100"
            >
              <option value="">All Difficulties</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
            <select
              value={splitFilter}
              onChange={(e) => setSplitFilter(e.target.value)}
              aria-label="Filter by split"
              className="flex-1 bg-graphite-950 border border-graphite-700 rounded px-3 py-1.5 text-sm text-graphite-100"
            >
              <option value="">All Splits</option>
              <option value="train">train</option>
              <option value="validation">validation</option>
              <option value="test">test</option>
            </select>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono border border-graphite-700 bg-graphite-850 hover:bg-graphite-800 text-graphite-300 rounded shrink-0"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Reset
              </button>
            )}
          </div>
        </div>
      </form>

      {listError && (
        <div className="p-3.5 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft flex items-center justify-between">
          <span>Error loading scenarios: {listError}</span>
          <button
            onClick={() => loadList()}
            className="px-2.5 py-1 bg-graphite-900 border border-graphite-700 rounded text-graphite-200"
          >
            Retry
          </button>
        </div>
      )}

      {/* Master-Detail Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 bg-graphite-900 border border-graphite-700 rounded p-3 max-h-[820px] overflow-y-auto space-y-2">
          <div className="px-2 py-1 text-xs font-mono text-graphite-400 uppercase flex justify-between">
            <span>Scenarios ({scenarios.length})</span>
            {loadingList && <span className="text-amber-400">Loading...</span>}
          </div>

          {!loadingList && scenarios.length === 0 ? (
            <div className="p-6 text-center text-xs font-mono text-graphite-400 border border-dashed border-graphite-700 rounded">
              No scenarios match the current search or filters.
            </div>
          ) : (
            scenarios.map((scn) => {
              const active = scn.id === selectedId;
              return (
                <button
                  key={scn.id}
                  onClick={() => setSelectedId(scn.id)}
                  className={`w-full text-left p-3 rounded border transition-colors ${
                    active
                      ? 'bg-graphite-800 border-amber-500/50'
                      : 'bg-graphite-850 border-graphite-700 hover:border-graphite-600'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-amber-400 font-semibold truncate">
                      {scn.id}
                    </span>
                    <StatusBadge
                      label={scn.is_healthy ? 'healthy' : scn.fault_severity}
                      tone={
                        scn.is_healthy
                          ? 'green'
                          : scn.fault_severity === 'critical'
                            ? 'red'
                            : 'amber'
                      }
                    />
                  </div>
                  <div className="text-xs text-graphite-200 mt-1">{scn.machine_type}</div>
                  <div className="text-[11px] font-mono text-graphite-400 mt-0.5">
                    {scn.fault_type} · {scn.difficulty}
                  </div>
                </button>
              );
            })
          )}
        </div>

        <div className="lg:col-span-8 space-y-5">
          {loadingDetail && (
            <div className="p-8 bg-graphite-900 border border-graphite-700 rounded text-xs font-mono text-graphite-400">
              Loading scenario artifacts and telemetry...
            </div>
          )}

          {!loadingDetail && detailError && (
            <div className="p-6 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft">
              Failed to load scenario details: {detailError}
            </div>
          )}

          {!loadingDetail && !detailError && !detail && (
            <div className="p-8 bg-graphite-900 border border-graphite-700 rounded text-xs font-mono text-graphite-400 text-center">
              Select a scenario from the left list to inspect its telemetry, visuals, and tasks.
            </div>
          )}

          {!loadingDetail && detail && (
            <>
              {/* Metadata Header */}
              <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-amber-400">
                        {detail.id}
                      </span>
                      <StatusBadge
                        label={detail.validation_status}
                        tone={detail.validation_status === 'valid' ? 'green' : 'red'}
                      />
                      <StatusBadge label={`DIFFICULTY: ${detail.difficulty}`} />
                      <StatusBadge label={`SPLIT: ${detail.split ?? 'train'}`} />
                      <StatusBadge label={`v${detail.dataset_version ?? '1.1.0'}`} />
                      <StatusBadge
                        label={detail.is_healthy ? 'HEALTHY BASELINE' : `SEVERITY: ${detail.fault_severity}`}
                        tone={detail.is_healthy ? 'green' : detail.fault_severity === 'critical' ? 'red' : 'amber'}
                      />
                    </div>
                    <h2 className="text-lg font-semibold text-graphite-100 mt-2">
                      {detail.machine_type}
                    </h2>
                    <div className="text-xs font-mono text-graphite-400 mt-1 flex flex-wrap gap-x-4 gap-y-1">
                      <span>Domain: <strong className="text-graphite-200 font-normal">{detail.domain}</strong></span>
                      <span>Fault Category: <strong className="text-graphite-200 font-normal">{detail.fault_category}</strong></span>
                      <span>Fault Type: <strong className="text-graphite-200 font-normal">{detail.fault_type}</strong></span>
                      <span>Seed: <strong className="text-graphite-200 font-normal">{detail.seed}</strong></span>
                    </div>
                  </div>

                  <button
                    onClick={() => setRevealTruth(!revealTruth)}
                    className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs font-mono rounded border ${
                      revealTruth
                        ? 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                        : 'bg-graphite-850 border-graphite-600 text-graphite-200 hover:border-amber-500'
                    }`}
                  >
                    {revealTruth ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    {revealTruth ? 'Hide Ground Truth' : 'Reveal Ground Truth'}
                  </button>
                </div>

                {/* Instrument Readings */}
                <div>
                  <div className="text-[11px] font-mono uppercase tracking-wider text-graphite-400 mb-2">
                    Instrument Readings & Operating Conditions
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Pressure</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {detail.instrument_readings.pressure_bar} bar
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Spec [{detail.instrument_readings.pressure_normal_min}–{detail.instrument_readings.pressure_normal_max}]
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Temperature</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {detail.instrument_readings.temperature_c} °C
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Spec [{detail.instrument_readings.temperature_normal_min}–{detail.instrument_readings.temperature_normal_max}] °C
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Vibration</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {detail.instrument_readings.vibration_mm_s} mm/s
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Max {detail.instrument_readings.vibration_normal_max} mm/s
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Operating State</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {String(detail.operating_conditions.current_rpm ?? '--')} RPM ({String(detail.operating_conditions.load_pct ?? '--')}%)
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Lube: {String(detail.operating_conditions.lubrication_state ?? '')} · {activeLamps.length} alarm(s)
                      </div>
                    </div>
                  </div>
                </div>

                {/* Component Metrics */}
                <div>
                  <div className="text-[11px] font-mono uppercase tracking-wider text-graphite-400 mb-2">
                    Component Deterioration Metrics
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Gear Condition</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {String(comp.tooth_wear_pct ?? '--')}% wear
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Chipped teeth: {String(comp.chipped_teeth_count ?? 0)}
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Bearing Condition</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {String(comp.bearing_spall_count ?? 0)} spall(s)
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Clearance: {String(comp.bearing_clearance_mm ?? '--')} mm
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Surface Crack</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {String(comp.crack_length_mm ?? 0)} × {String(comp.crack_depth_mm ?? 0)} mm
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400 truncate">
                        Zone: {String(comp.crack_location ?? 'none')}
                      </div>
                    </div>
                    <div className="p-2.5 bg-graphite-850 border border-graphite-700 rounded">
                      <div className="text-[11px] font-mono text-graphite-400">Shaft Alignment</div>
                      <div className="text-sm font-mono text-graphite-100 mt-0.5">
                        {String(comp.shaft_offset_mm ?? '--')} mm
                      </div>
                      <div className="text-[10px] font-mono text-graphite-400">
                        Angle: {String(comp.shaft_angle_deg ?? '--')} deg
                      </div>
                    </div>
                  </div>
                </div>

                {/* Machine Configuration */}
                <div className="p-3 bg-graphite-850 border border-graphite-700 rounded space-y-2">
                  <div className="text-[11px] font-mono uppercase tracking-wider text-graphite-400">
                    Machine Configuration
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs font-mono">
                    <div>
                      <span className="text-graphite-400">Rated RPM: </span>
                      <span className="text-graphite-100">{String(cfg.rated_rpm ?? '--')}</span>
                    </div>
                    <div>
                      <span className="text-graphite-400">Capacity: </span>
                      <span className="text-graphite-100">{String(cfg.load_capacity_kw ?? '--')} kW</span>
                    </div>
                    <div>
                      <span className="text-graphite-400">Teeth: </span>
                      <span className="text-graphite-100">{String(cfg.gear_teeth ?? '--')}</span>
                    </div>
                    <div>
                      <span className="text-graphite-400">Shaft Ø: </span>
                      <span className="text-graphite-100">{String(cfg.shaft_diameter_mm ?? '--')} mm</span>
                    </div>
                    <div className="col-span-2 sm:col-span-1 truncate">
                      <span className="text-graphite-400">Runtime: </span>
                      <span className="text-graphite-100">{String(detail.operating_conditions.runtime_hours ?? '--')} h</span>
                    </div>
                  </div>
                  <div className="text-[11px] font-mono text-graphite-400">
                    Bearing Spec: <span className="text-graphite-200">{String(cfg.bearing_type ?? '--')}</span>
                  </div>
                  {subsystems.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {subsystems.map((sub) => (
                        <StatusBadge key={sub} label={sub} />
                      ))}
                    </div>
                  )}
                </div>

                {revealTruth && (
                  <div className="p-4 bg-graphite-950 border border-amber-500/40 rounded space-y-2">
                    <div className="text-xs font-mono uppercase tracking-wider text-amber-400">
                      Deterministic Ground Truth
                    </div>
                    <div className="text-sm text-graphite-100">
                      {detail.ground_truth.summary_answer}
                    </div>
                    <div className="text-xs font-mono text-graphite-300">
                      Expected Evidence IDs: {detail.ground_truth.expected_evidence_ids.join(', ')}
                    </div>
                    <ul className="list-disc list-inside text-xs text-graphite-400 space-y-1 pt-1">
                      {detail.ground_truth.reasoning_steps.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Visual Evidence Gallery */}
              <div className="bg-graphite-900 border border-graphite-700 rounded p-5">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-mono uppercase tracking-wider text-graphite-200">
                    Synthetic Visual Evidence ({detail.evidences.length})
                  </h3>
                  <span className="text-[11px] font-mono text-graphite-400">
                    Click any image to inspect full-size
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {detail.evidences.map((ev) => (
                    <div
                      key={ev.id}
                      className="bg-graphite-950 border border-graphite-700 hover:border-amber-500/50 rounded overflow-hidden transition-colors group"
                    >
                      <button
                        type="button"
                        onClick={() => setInspectedEvidence(ev)}
                        className="w-full block text-left relative focus:outline-none"
                      >
                        <img
                          src={resolveAssetUrl(ev.relative_url)}
                          alt={ev.title}
                          className="w-full h-auto block border-b border-graphite-700"
                        />
                        <span className="absolute top-2 right-2 p-1.5 rounded bg-graphite-950/85 border border-graphite-700 text-graphite-300 group-hover:text-amber-400">
                          <Maximize2 className="w-3.5 h-3.5" />
                        </span>
                      </button>
                      <div className="p-2.5 flex items-center justify-between text-xs gap-2">
                        <span className="text-graphite-200 font-medium truncate">{ev.title}</span>
                        <span className="font-mono text-amber-400 shrink-0">{ev.id}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Reasoning Tasks */}
              <div className="bg-graphite-900 border border-graphite-700 rounded p-5 space-y-3">
                <h3 className="text-sm font-mono uppercase tracking-wider text-graphite-200">
                  Generated Reasoning Tasks ({detail.tasks.length})
                </h3>
                {detail.tasks.map((t) => (
                  <div
                    key={t.id}
                    className="p-3.5 bg-graphite-850 border border-graphite-700 rounded space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-amber-400">{t.id}</span>
                        <StatusBadge label={t.task_type} />
                      </div>
                      <span className="text-[11px] font-mono text-graphite-400">
                        Refs: {t.evidence_references.join(', ')}
                      </span>
                    </div>
                    <p className="text-sm text-graphite-100">{t.question}</p>
                    {revealTruth && (
                      <div className="pt-2 border-t border-graphite-700 text-xs space-y-1">
                        <div className="text-emerald-soft font-mono">
                          Expected: {t.expected_answer}
                        </div>
                        <div className="text-graphite-400">{t.reasoning_explanation}</div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Enlarged Image Inspection Modal */}
      {inspectedEvidence && detail && (
        <div
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setInspectedEvidence(null)}
          role="dialog"
          aria-modal="true"
          aria-label={`Inspect ${inspectedEvidence.title}`}
        >
          <div
            className="bg-graphite-900 border border-graphite-700 rounded max-w-5xl w-full max-h-[92vh] flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-4 py-3 border-b border-graphite-700 flex items-center justify-between gap-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-amber-400 font-semibold">
                    {inspectedEvidence.id}
                  </span>
                  <StatusBadge label={inspectedEvidence.file_format} />
                  <span className="text-xs font-mono text-graphite-400">
                    {inspectedEvidence.width}×{inspectedEvidence.height}
                  </span>
                </div>
                <div className="text-sm font-medium text-graphite-100 truncate mt-0.5">
                  {inspectedEvidence.title}
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  disabled={inspectedIndex <= 0}
                  onClick={() =>
                    inspectedIndex > 0 && setInspectedEvidence(detail.evidences[inspectedIndex - 1])
                  }
                  className="p-1.5 rounded border border-graphite-700 text-graphite-300 hover:text-amber-400 disabled:opacity-40"
                  aria-label="Previous image"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  disabled={inspectedIndex < 0 || inspectedIndex >= detail.evidences.length - 1}
                  onClick={() =>
                    inspectedIndex >= 0 &&
                    inspectedIndex < detail.evidences.length - 1 &&
                    setInspectedEvidence(detail.evidences[inspectedIndex + 1])
                  }
                  className="p-1.5 rounded border border-graphite-700 text-graphite-300 hover:text-amber-400 disabled:opacity-40"
                  aria-label="Next image"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setInspectedEvidence(null)}
                  className="p-1.5 rounded border border-graphite-700 text-graphite-300 hover:text-amber-400"
                  aria-label="Close modal"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="p-4 overflow-auto flex-1 bg-graphite-950 flex items-center justify-center">
              <img
                src={resolveAssetUrl(inspectedEvidence.relative_url)}
                alt={inspectedEvidence.title}
                className="max-w-full max-h-[70vh] object-contain border border-graphite-700 rounded"
              />
            </div>

            <div className="px-4 py-2.5 border-t border-graphite-700 bg-graphite-900 text-[11px] font-mono text-graphite-400 flex flex-wrap justify-between gap-2">
              <span>Type: {inspectedEvidence.evidence_type}</span>
              <span>
                Snapshot: {JSON.stringify(inspectedEvidence.metadata_snapshot)}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
