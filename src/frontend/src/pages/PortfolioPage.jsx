import React, { useState } from 'react';
import { AlertTriangle, Briefcase, Play, ShieldAlert } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, formatCurrency } from '../services/api';

export default function PortfolioPage({ bonds, onOpenReportById }) {
  const [selectedIds, setSelectedIds] = useState(() =>
    bonds.slice(0, 8).map((b) => b.bond_id)
  );
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const toggleBond = (bondId) => {
    setSelectedIds((prev) =>
      prev.includes(bondId) ? prev.filter((id) => id !== bondId) : [...prev, bondId]
    );
  };

  const selectPreset = (count) => {
    setSelectedIds(bonds.slice(0, count).map((b) => b.bond_id));
  };

  const runPortfolioValuation = async () => {
    if (selectedIds.length === 0) {
      setError('Select at least one bond for portfolio analysis.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const res = await api.calculateBatchValuation({ bond_ids: selectedIds });
      setResult(res);
    } catch (err) {
      setError(err.message || 'Batch valuation failed.');
    } finally {
      setLoading(false);
    }
  };

  const ps = result?.portfolio_summary;

  return (
    <div className="space-y-6">
      {/* Portfolio Builder */}
      <div className="terminal-card p-5 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Briefcase className="w-4 h-4 text-sky-400" />
              Multi-Bond Portfolio Valuation &amp; Covariance-Adjusted Uncertainty
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Select bonds from the catalog ({selectedIds.length} selected) to compute correlated portfolio uncertainty bands.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => selectPreset(8)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
            >
              First 8 Bonds
            </button>
            <button
              onClick={() => selectPreset(20)}
              className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
            >
              First 20 Bonds
            </button>
            <button
              onClick={runPortfolioValuation}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" />
              {loading ? 'Valuing Portfolio...' : 'Run Portfolio Valuation'}
            </button>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <div className="max-h-44 overflow-y-auto grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2 border border-slate-800 rounded-lg p-3 bg-slate-950/50">
          {bonds.slice(0, 60).map((b) => {
            const checked = selectedIds.includes(b.bond_id);
            return (
              <label
                key={b.bond_id}
                className={`flex items-center gap-2 px-2.5 py-1.5 rounded border text-xs cursor-pointer transition-colors ${
                  checked
                    ? 'bg-sky-500/15 border-sky-500/40 text-sky-200'
                    : 'bg-slate-900 border-slate-800 text-slate-400 hover:border-slate-700'
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggleBond(b.bond_id)}
                  className="accent-sky-500"
                />
                <span className="font-mono truncate">{b.bond_id}</span>
                <span className="text-[10px] text-slate-400 ml-auto">{b.credit_rating}</span>
              </label>
            );
          })}
        </div>
      </div>

      {/* Results */}
      {result && ps && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <div className="terminal-card p-5">
              <div className="text-xs text-slate-400">Total Estimated Portfolio Value</div>
              <div className="text-2xl font-bold font-mono text-emerald-300 mt-1.5">
                {formatCurrency(ps.total_estimated_value)}
              </div>
              <div className="text-xs text-slate-400 mt-1">{ps.total_bonds} bonds aggregated</div>
            </div>

            <div className="terminal-card p-5">
              <div className="text-xs text-slate-400">Correlation-Adjusted 95% Band</div>
              <div className="text-base font-bold font-mono text-amber-300 mt-2">
                {formatCurrency(ps.correlation_adjusted_95_lower)} –{' '}
                {formatCurrency(ps.correlation_adjusted_95_upper)}
              </div>
              <div className="text-xs text-slate-400 mt-1 font-mono">
                Width: {formatCurrency(ps.correlation_adjusted_95_width)} (avg ρ=
                {ps.average_pairwise_correlation})
              </div>
            </div>

            <div className="terminal-card p-5">
              <div className="text-xs text-slate-400">Naive vs Correlated 95% Width</div>
              <div className="text-sm font-mono text-slate-200 mt-2">
                Naive Indep: {formatCurrency(ps.naive_independent_95_width)}
              </div>
              <div className="text-sm font-mono text-rose-300 mt-0.5">
                Comonotonic: {formatCurrency(ps.fully_correlated_95_width)}
              </div>
            </div>

            <div className="terminal-card p-5">
              <div className="text-xs text-slate-400">Data &amp; Width Risk Flags</div>
              <div className="text-sm font-mono text-amber-300 mt-2 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4" /> Insufficient/Low Data:{' '}
                {ps.insufficient_data_count}
              </div>
              <div className="text-sm font-mono text-rose-300 mt-1 flex items-center gap-1.5">
                <ShieldAlert className="w-4 h-4" /> Wide Intervals (&gt;6%): {ps.wide_interval_count}
              </div>
            </div>
          </div>

          <div className="terminal-card p-4 border-sky-500/25 text-xs text-slate-300 leading-relaxed">
            <strong className="text-sky-300">Covariance Methodology:</strong> {ps.methodology_note}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="terminal-card p-5">
              <h3 className="text-sm font-semibold text-white mb-3">
                Portfolio Valuation Distribution (% of Face)
              </h3>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.distribution_buckets || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="range" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        color: '#f8fafc',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="count" name="Bonds" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="terminal-card p-5 lg:col-span-2 overflow-x-auto">
              <h3 className="text-sm font-semibold text-white mb-3">
                Bond-Wise Valuations &amp; Uncertainty Intervals
              </h3>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 px-2">Bond ID</th>
                    <th className="py-2 px-2">Rating</th>
                    <th className="py-2 px-2">Liquidity</th>
                    <th className="py-2 px-2 text-right">Est. Value</th>
                    <th className="py-2 px-2 text-right">95% Interval</th>
                    <th className="py-2 px-2 text-right">Width</th>
                    <th className="py-2 px-2">Data</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {(result.items || []).map((it) => (
                    <tr
                      key={it.bond_id}
                      onClick={() => onOpenReportById(it.valuation_id)}
                      className="hover:bg-slate-800/40 cursor-pointer"
                    >
                      <td className="py-2 px-2 text-sky-300">{it.bond_id}</td>
                      <td className="py-2 px-2 text-slate-200">{it.credit_rating}</td>
                      <td className="py-2 px-2 font-sans text-slate-300">
                        {it.liquidity_indicator}
                      </td>
                      <td className="py-2 px-2 text-right text-emerald-300">
                        {formatCurrency(it.estimated_fair_value, it.currency)}
                      </td>
                      <td className="py-2 px-2 text-right text-slate-300">
                        {formatCurrency(it.interval_95_lower, it.currency)} –{' '}
                        {formatCurrency(it.interval_95_upper, it.currency)}
                      </td>
                      <td className="py-2 px-2 text-right text-amber-300">
                        {formatCurrency(it.interval_95_width, it.currency)}
                      </td>
                      <td className="py-2 px-2 font-sans">
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] ${
                            it.data_sufficiency === 'HIGH'
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : it.data_sufficiency === 'MODERATE'
                              ? 'bg-sky-500/15 text-sky-300'
                              : 'bg-amber-500/15 text-amber-300'
                          }`}
                        >
                          {it.data_sufficiency}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
