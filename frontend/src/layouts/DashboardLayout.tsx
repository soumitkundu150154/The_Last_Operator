import React from 'react';
import {
  Activity,
  CheckSquare,
  Cpu,
  Database,
  Download,
  Factory,
  FlaskConical,
  Menu,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react';
import type { HealthStatus } from '../types/benchmark';

export type NavSection =
  | 'overview'
  | 'generator'
  | 'explorer'
  | 'modellab'
  | 'evaluation'
  | 'validation'
  | 'export'
  | 'settings';

interface DashboardLayoutProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  health: HealthStatus | null;
  children: React.ReactNode;
}

const NAV_ITEMS: { id: NavSection; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview', icon: Activity },
  { id: 'generator', label: 'Scenario Generator', icon: Factory },
  { id: 'explorer', label: 'Dataset Explorer', icon: Database },
  { id: 'modellab', label: 'Model Lab', icon: FlaskConical },
  { id: 'evaluation', label: 'Model Evaluation', icon: Cpu },
  { id: 'validation', label: 'Validation Center', icon: ShieldCheck },
  { id: 'export', label: 'Export Dataset', icon: Download },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  activeSection,
  onSelectSection,
  health,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = React.useState(false);

  const sidebarContent = (
    <div className="flex flex-col h-full bg-graphite-900 border-r border-graphite-700">
      <div className="px-5 py-5 border-b border-graphite-700">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded bg-amber-500/15 border border-amber-500/40 flex items-center justify-center">
            <CheckSquare className="w-4 h-4 text-amber-400" />
          </div>
          <div>
            <div className="text-xs font-mono uppercase tracking-[0.18em] text-amber-400 font-semibold">
              The Last Operator
            </div>
            <div className="text-[11px] text-graphite-400">
              Visual Benchmark v1.0
            </div>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeSection === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onSelectSection(item.id);
                setMobileOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3 py-2.5 text-sm rounded transition-colors border ${
                active
                  ? 'bg-graphite-800 text-amber-400 border-amber-500/35 font-medium'
                  : 'text-graphite-300 border-transparent hover:bg-graphite-850 hover:text-graphite-100'
              }`}
            >
              <Icon className={`w-4 h-4 ${active ? 'text-amber-400' : 'text-graphite-400'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-graphite-700 bg-graphite-950/60">
        <div className="text-[11px] font-mono uppercase tracking-wider text-graphite-400 mb-2">
          Engine Telemetry
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className="text-graphite-300">API Status</span>
          <span
            className={`font-mono ${
              health?.status === 'ok' ? 'text-emerald-soft' : 'text-crimson-soft'
            }`}
          >
            {health?.status === 'ok' ? 'ONLINE' : 'OFFLINE'}
          </span>
        </div>
        <div className="flex items-center justify-between text-xs mt-1.5">
          <span className="text-graphite-300">SQLite Store</span>
          <span className="font-mono text-graphite-100">
            {health?.scenario_count ?? '--'} SCN
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-graphite-950 text-graphite-100">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div
            className="flex-1 bg-black/60"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-graphite-700 bg-graphite-900/80 backdrop-blur px-4 lg:px-8 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="lg:hidden p-1.5 rounded border border-graphite-700 text-graphite-300 hover:text-amber-400"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
            <span className="text-xs font-mono uppercase tracking-widest text-graphite-400">
              Industrial Fault Reasoning // Synthetic Visual Task Factory
            </span>
          </div>
          <div className="flex items-center gap-3 text-xs font-mono">
            <span className="hidden sm:inline text-graphite-400">
              Deterministic Ground-Truth Engine
            </span>
            <span
              className={`w-2 h-2 rounded-full ${
                health?.status === 'ok' ? 'bg-emerald-soft' : 'bg-crimson-soft'
              }`}
            />
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
};
