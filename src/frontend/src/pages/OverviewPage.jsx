import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, Database, Layers, TrendingUp } from 'lucide-react';
import ValuationDistChart from '../charts/ValuationDistChart';
import BondTable from '../components/BondTable';
import BondFormModal from '../components/BondFormModal';
import CsvUploadModal from '../components/CsvUploadModal';
import { api, formatCurrency } from '../services/api';

export default function OverviewPage({
  overview,
  bonds,
  searchValue,
  onSearchChange,
  liquidityFilter,
  onLiquidityFilterChange,
  onRefreshAll,
  onValuateBond,
  onOpenReportById,
}) {
  const [formOpen, setFormOpen] = useState(false);
  const [editingBond, setEditingBond] = useState(null);
  const [csvOpen, setCsvOpen] = useState(false);

  const handleSaveBond = async (payload, isEdit) => {
    if (isEdit) {
      await api.updateBond(payload.bond_id, payload);
    } else {
      await api.createBond(payload);
    }
    await onRefreshAll();
  };

  const handleDeleteBond = async (bondId) => {
    if (!window.confirm(`Delete bond ${bondId}?`)) return;
    await api.deleteBond(bondId);
    await onRefreshAll();
  };

  const handleCsvUpload = async (file) => {
    const res = await api.uploadBondsCsv(file);
    await onRefreshAll();
    return res;
  };

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="terminal-card p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Bonds in Catalog</span>
            <Database className="w-4 h-4 text-sky-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-white mt-2">
            {overview?.total_bonds_in_catalog ?? '—'}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            {overview?.synthetic_bonds_in_catalog ?? 0} simulated ·{' '}
            {overview?.total_valuations_run ?? 0} valuations saved
          </div>
        </div>

        <div className="terminal-card p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Avg Estimated Bond Value</span>
            <TrendingUp className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-emerald-300 mt-2">
            {formatCurrency(overview?.average_estimated_value)}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Across evaluated portfolio &amp; catalog sample
          </div>
        </div>

        <div className="terminal-card p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>High Uncertainty Bonds</span>
            <AlertTriangle className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-amber-300 mt-2">
            {overview?.high_uncertainty_bonds ?? '—'}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Low / Illiquid tier or missing YTM observations
          </div>
        </div>

        <div className="terminal-card p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Model Test Error &amp; Coverage</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-white mt-2">
            {overview ? `${overview.average_model_mae_pct.toFixed(2)}%` : '—'}
            <span className="text-xs font-normal text-slate-400 ml-1.5">MAE</span>
          </div>
          <div className="text-xs text-emerald-300 mt-1 font-mono">
            Cov: {overview ? `${(overview.empirical_coverage_90 * 100).toFixed(1)}%` : '—'} (90%) ·{' '}
            {overview ? `${(overview.empirical_coverage_95 * 100).toFixed(1)}%` : '—'} (95%)
          </div>
        </div>
      </div>

      {/* Charts + Model Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="terminal-card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-white">Bond Valuation Distribution (% of Face)</h3>
              <p className="text-xs text-slate-400">
                ML-estimated clean prices across catalog sample
              </p>
            </div>
          </div>
          <ValuationDistChart data={overview?.valuation_distribution || []} />
        </div>

        <div className="terminal-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Model &amp; Liquidity Summary</h3>
            <Layers className="w-4 h-4 text-sky-400" />
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1.5 border-b border-slate-800">
              <span className="text-slate-400">Selected Estimator</span>
              <span className="font-mono text-sky-300">{overview?.selected_model || '—'}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-800">
              <span className="text-slate-400">Held-Out Test RMSE</span>
              <span className="font-mono text-white">
                {overview ? `${overview.average_model_rmse_pct.toFixed(2)}%` : '—'}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-800">
              <span className="text-slate-400">95% Conformal Coverage</span>
              <span className="font-mono text-emerald-300">
                {overview ? `${(overview.empirical_coverage_95 * 100).toFixed(2)}%` : '—'}
              </span>
            </div>
          </div>

          <div className="space-y-2 pt-1">
            <div className="text-xs font-medium text-slate-300">Catalog Liquidity Breakdown</div>
            {(overview?.liquidity_breakdown || []).map((item) => {
              const total = overview?.total_bonds_in_catalog || 1;
              const pct = Math.round((item.count / total) * 100);
              return (
                <div key={item.liquidity} className="space-y-1">
                  <div className="flex justify-between text-[11px] text-slate-400">
                    <span>{item.liquidity}</span>
                    <span className="font-mono text-slate-200">{item.count} ({pct}%)</span>
                  </div>
                  <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        item.liquidity === 'High'
                          ? 'bg-emerald-500'
                          : item.liquidity === 'Medium'
                          ? 'bg-sky-500'
                          : item.liquidity === 'Low'
                          ? 'bg-amber-500'
                          : 'bg-rose-500'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Latest Valuation Activity */}
      <div className="terminal-card p-5 space-y-3">
        <div>
          <h3 className="text-sm font-semibold text-white">Latest Valuation Activity</h3>
          <p className="text-xs text-slate-400">
            Click any valuation record to inspect the full Sections A–G report.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 uppercase tracking-wider">
                <th className="py-2 px-3">Valuation ID</th>
                <th className="py-2 px-3">Bond ID</th>
                <th className="py-2 px-3">Issuer</th>
                <th className="py-2 px-3 text-right">Est. Fair Value</th>
                <th className="py-2 px-3 text-right">95% Conformal Interval</th>
                <th className="py-2 px-3">Calibration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(overview?.latest_valuations || []).map((v) => (
                <tr
                  key={v.valuation_id}
                  onClick={() => onOpenReportById(v.valuation_id)}
                  className="hover:bg-slate-800/40 cursor-pointer transition-colors"
                >
                  <td className="py-2.5 px-3 font-mono text-sky-300">{v.valuation_id}</td>
                  <td className="py-2.5 px-3 font-mono text-slate-200">{v.bond_id}</td>
                  <td className="py-2.5 px-3 text-slate-300">{v.issuer_name}</td>
                  <td className="py-2.5 px-3 text-right font-mono text-emerald-300 font-semibold">
                    {formatCurrency(v.estimated_fair_value)}
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono text-slate-300">
                    {formatCurrency(v.interval_95_lower)} – {formatCurrency(v.interval_95_upper)}
                  </td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] border ${
                        v.calibration_status === 'CALIBRATED'
                          ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                          : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                      }`}
                    >
                      {v.calibration_status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bond Catalog Management */}
      <BondTable
        bonds={bonds}
        searchValue={searchValue}
        onSearchChange={onSearchChange}
        liquidityFilter={liquidityFilter}
        onLiquidityFilterChange={onLiquidityFilterChange}
        onValuateBond={onValuateBond}
        onEditBond={(b) => {
          setEditingBond(b);
          setFormOpen(true);
        }}
        onDeleteBond={handleDeleteBond}
        onOpenCreate={() => {
          setEditingBond(null);
          setFormOpen(true);
        }}
        onOpenCsv={() => setCsvOpen(true)}
      />

      <BondFormModal
        isOpen={formOpen}
        initialBond={editingBond}
        onClose={() => setFormOpen(false)}
        onSave={handleSaveBond}
      />

      <CsvUploadModal
        isOpen={csvOpen}
        onClose={() => setCsvOpen(false)}
        onUpload={handleCsvUpload}
      />
    </div>
  );
}
