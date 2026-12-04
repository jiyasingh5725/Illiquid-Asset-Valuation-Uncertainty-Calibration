import React from 'react';
import {
  Activity,
  BarChart3,
  Briefcase,
  Calculator,
  FileSpreadsheet,
  LayoutDashboard,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview & Data', icon: LayoutDashboard },
  { id: 'valuation', label: 'Bond Valuation', icon: Calculator },
  { id: 'report', label: 'Valuation Report', icon: FileSpreadsheet },
  { id: 'performance', label: 'Model Performance', icon: BarChart3 },
  { id: 'portfolio', label: 'Portfolio Analysis', icon: Briefcase },
];

export default function Layout({ activePage, onNavigate, health, children }) {
  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#070b14] text-slate-100">
      {/* Sidebar */}
      <aside className="w-full lg:w-64 bg-[#0b1120] border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col shrink-0">
        <div className="px-5 py-5 border-b border-slate-800 flex items-center justify-between lg:block">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center">
              <Activity className="w-5 h-5 text-sky-400" />
            </div>
            <div>
              <div className="font-bold tracking-tight text-white text-lg leading-none">
                Bond<span className="text-sky-400">IQ</span>
              </div>
              <div className="text-[11px] text-slate-400 mt-1">
                Illiquid Valuation &amp; Uncertainty
              </div>
            </div>
          </div>
        </div>

        <nav className="p-3 flex lg:flex-col gap-1.5 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
                  active
                    ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="mt-auto p-4 border-t border-slate-800 hidden lg:block space-y-3">
          <div className="rounded-lg bg-slate-900/90 border border-slate-800 p-3 text-xs space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Inference Engine</span>
              {health?.model_ready ? (
                <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                  <ShieldCheck className="w-3.5 h-3.5" /> Ready
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-amber-400 font-medium">
                  <ShieldAlert className="w-3.5 h-3.5" /> Loading
                </span>
              )}
            </div>
            <div className="text-slate-300 font-mono truncate">
              {health?.selected_model || 'Initializing...'}
            </div>
            <div className="text-slate-500">
              DB Bonds: <span className="text-slate-300 font-mono">{health?.total_bonds_in_db ?? '—'}</span>
            </div>
          </div>

          <div className="rounded-lg bg-amber-500/10 border border-amber-500/25 p-2.5 text-[11px] text-amber-200/90 leading-relaxed">
            Synthetic catalog &amp; panel data are simulated for calibration demonstration—never real market prints.
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 border-b border-slate-800 bg-[#0b1120]/70 backdrop-blur px-6 flex items-center justify-between">
          <div className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
            {NAV_ITEMS.find((n) => n.id === activePage)?.label}
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/25">
              Split Conformal 90% / 95%
            </span>
            <span className="hidden sm:inline text-slate-500 font-mono">
              API: {health?.status === 'ok' ? 'ONLINE' : 'CONNECTING'}
            </span>
          </div>
        </header>

        <div className="p-4 sm:p-6 max-w-[1440px] w-full mx-auto space-y-6">
          {children}
        </div>
      </main>
    </div>
  );
}
