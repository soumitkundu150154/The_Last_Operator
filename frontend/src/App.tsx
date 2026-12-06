import { useState } from 'react';
import { DashboardLayout, type NavSection } from './layouts/DashboardLayout';
import { useDashboardData } from './hooks/useBenchmarkData';
import { OverviewPage } from './pages/OverviewPage';
import { GeneratorPage } from './pages/GeneratorPage';
import { ExplorerPage } from './pages/ExplorerPage';
import { ModelLabPage } from './pages/ModelLabPage';
import { EvaluationPage } from './pages/EvaluationPage';
import { ValidationPage } from './pages/ValidationPage';
import { ExportPage } from './pages/ExportPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>('overview');
  const [focusedScenarioId, setFocusedScenarioId] = useState<string | null>(null);
  const { stats, health, loading, error, refresh } = useDashboardData();

  const handleInspectScenario = (scenarioId: string) => {
    setFocusedScenarioId(scenarioId);
    setActiveSection('explorer');
  };

  return (
    <DashboardLayout
      activeSection={activeSection}
      onSelectSection={setActiveSection}
      health={health}
    >
      {error && (
        <div className="mb-5 p-3.5 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft flex items-center justify-between">
          <span>Backend connection warning: {error}</span>
          <button
            onClick={refresh}
            className="px-2.5 py-1 bg-graphite-900 border border-graphite-700 rounded text-graphite-200"
          >
            Retry
          </button>
        </div>
      )}

      {activeSection === 'overview' && (
        <OverviewPage
          stats={stats}
          loading={loading}
          onRefresh={refresh}
          onNavigate={(sec) => setActiveSection(sec)}
        />
      )}

      {activeSection === 'generator' && (
        <GeneratorPage
          onGenerated={refresh}
          onInspectScenario={handleInspectScenario}
        />
      )}

      {activeSection === 'explorer' && (
        <ExplorerPage initialScenarioId={focusedScenarioId} />
      )}

      {activeSection === 'modellab' && <ModelLabPage onInferenceComplete={refresh} />}

      {activeSection === 'evaluation' && <EvaluationPage onEvaluated={refresh} />}

      {activeSection === 'validation' && <ValidationPage onValidated={refresh} />}

      {activeSection === 'export' && <ExportPage stats={stats} />}

      {activeSection === 'settings' && <SettingsPage health={health} />}
    </DashboardLayout>
  );
}

export default App;
