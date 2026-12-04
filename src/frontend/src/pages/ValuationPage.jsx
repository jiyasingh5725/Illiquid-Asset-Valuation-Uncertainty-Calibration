import React, { useEffect, useState } from 'react';
import { Calculator, Info, Play, Sparkles } from 'lucide-react';
import { api, formatCurrency } from '../services/api';

const DEFAULT_FORM = {
  bond_id: 'BOND-001',
  issuer_name: 'Apex Manufacturing Ltd',
  bond_type: 'Corporate',
  face_value: 10000,
  coupon_rate_pct: 8.0,
  coupon_frequency: 'Semiannual',
  day_count: '30/360',
  issue_date: '2023-12-05',
  maturity_date: '2031-12-03',
  valuation_date: '2026-12-04',
  credit_rating: 'AA',
  currency: 'INR',
  last_traded_price: 9700,
  last_traded_date: '2026-06-07',
  yield_to_maturity_pct: '',
  market_reference_rate_pct: '6.94',
  credit_spread_bps: '',
  liquidity_indicator: 'Low',
  liquidity_score: '0.32',
  num_historical_trades: 2,
};

export default function ValuationPage({ bonds, preselectedBond, onReportGenerated }) {
  const [form, setForm] = useState(DEFAULT_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const populateFromBond = (b) => {
    if (!b) return;
    setForm({
      bond_id: b.bond_id,
      issuer_name: b.issuer_name,
      bond_type: b.bond_type,
      face_value: b.face_value,
      coupon_rate_pct: Number((b.coupon_rate * 100).toFixed(4)),
      coupon_frequency: b.coupon_frequency,
      day_count: b.day_count,
      issue_date: b.issue_date,
      maturity_date: b.maturity_date,
      valuation_date: '2026-12-04',
      credit_rating: b.credit_rating,
      currency: b.currency,
      last_traded_price: b.last_traded_price ?? '',
      last_traded_date: b.last_traded_date ?? '',
      yield_to_maturity_pct:
        b.yield_to_maturity !== null && b.yield_to_maturity !== undefined
          ? Number((b.yield_to_maturity * 100).toFixed(4))
          : '',
      market_reference_rate_pct:
        b.market_reference_rate !== null && b.market_reference_rate !== undefined
          ? Number((b.market_reference_rate * 100).toFixed(4))
          : '',
      credit_spread_bps:
        b.credit_spread !== null && b.credit_spread !== undefined
          ? Number((b.credit_spread * 10000).toFixed(1))
          : '',
      liquidity_indicator: b.liquidity_indicator,
      liquidity_score: b.liquidity_score ?? '',
      num_historical_trades: b.transactions?.length ?? 0,
    });
  };

  useEffect(() => {
    if (preselectedBond) {
      populateFromBond(preselectedBond);
    }
  }, [preselectedBond]);

  const handleSelectExisting = (bondId) => {
    if (!bondId) return;
    const found = bonds.find((b) => b.bond_id === bondId);
    if (found) populateFromBond(found);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const payload = {
        bond_id: form.bond_id.trim() || null,
        issuer_name: form.issuer_name.trim(),
        bond_type: form.bond_type,
        face_value: Number(form.face_value),
        coupon_rate: Number(form.coupon_rate_pct) / 100,
        coupon_frequency: form.coupon_frequency,
        day_count: form.day_count,
        issue_date: form.issue_date,
        maturity_date: form.maturity_date,
        valuation_date: form.valuation_date,
        credit_rating: form.credit_rating.trim().toUpperCase(),
        currency: form.currency,
        last_traded_price: form.last_traded_price === '' ? null : Number(form.last_traded_price),
        last_traded_date: form.last_traded_date === '' ? null : form.last_traded_date,
        yield_to_maturity:
          form.yield_to_maturity_pct === '' ? null : Number(form.yield_to_maturity_pct) / 100,
        market_reference_rate:
          form.market_reference_rate_pct === ''
            ? null
            : Number(form.market_reference_rate_pct) / 100,
        credit_spread:
          form.credit_spread_bps === '' ? null : Number(form.credit_spread_bps) / 10000,
        liquidity_indicator: form.liquidity_indicator,
        liquidity_score: form.liquidity_score === '' ? null : Number(form.liquidity_score),
        num_historical_trades: Number(form.num_historical_trades || 0),
        save_report: true,
      };
      const report = await api.calculateValuation(payload);
      onReportGenerated(report);
    } catch (err) {
      setError(err.message || 'Valuation calculation failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="terminal-card p-6 lg:col-span-2 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Calculator className="w-4 h-4 text-sky-400" />
              Illiquid Bond Fair-Value Inference
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Select a catalog bond or enter custom terms. Leave YTM or last trade blank to simulate sparse market observations.
            </p>
          </div>
          <select
            value={bonds.some((b) => b.bond_id === form.bond_id) ? form.bond_id : ''}
            onChange={(e) => handleSelectExisting(e.target.value)}
            className="terminal-input sm:w-64 text-xs"
          >
            <option value="">Load Existing Bond...</option>
            {bonds.map((b) => (
              <option key={b.bond_id} value={b.bond_id}>
                {b.bond_id} · {b.issuer_name} ({b.credit_rating})
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Bond ID</label>
            <input
              className="terminal-input font-mono"
              value={form.bond_id}
              onChange={(e) => setForm({ ...form, bond_id: e.target.value })}
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-slate-400 mb-1">Issuer Name</label>
            <input
              className="terminal-input"
              value={form.issuer_name}
              onChange={(e) => setForm({ ...form, issuer_name: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Bond Type</label>
            <select
              className="terminal-input"
              value={form.bond_type}
              onChange={(e) => setForm({ ...form, bond_type: e.target.value })}
            >
              <option>Corporate</option>
              <option>Government</option>
              <option>Financial</option>
              <option>Infrastructure</option>
              <option>Municipal</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Credit Rating</label>
            <input
              className="terminal-input font-mono"
              value={form.credit_rating}
              onChange={(e) => setForm({ ...form, credit_rating: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Currency</label>
            <select
              className="terminal-input"
              value={form.currency}
              onChange={(e) => setForm({ ...form, currency: e.target.value })}
            >
              <option>INR</option>
              <option>USD</option>
              <option>EUR</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Face Value</label>
            <input
              type="number"
              step="any"
              className="terminal-input font-mono"
              value={form.face_value}
              onChange={(e) => setForm({ ...form, face_value: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Coupon Rate (%)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input font-mono"
              value={form.coupon_rate_pct}
              onChange={(e) => setForm({ ...form, coupon_rate_pct: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Coupon Frequency</label>
            <select
              className="terminal-input"
              value={form.coupon_frequency}
              onChange={(e) => setForm({ ...form, coupon_frequency: e.target.value })}
            >
              <option>Annual</option>
              <option>Semiannual</option>
              <option>Quarterly</option>
              <option>Zero</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Day-Count Convention</label>
            <select
              className="terminal-input"
              value={form.day_count}
              onChange={(e) => setForm({ ...form, day_count: e.target.value })}
            >
              <option>Actual/Actual</option>
              <option>30/360</option>
              <option>Actual/365</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Issue Date</label>
            <input
              type="date"
              className="terminal-input font-mono"
              value={form.issue_date}
              onChange={(e) => setForm({ ...form, issue_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Maturity Date</label>
            <input
              type="date"
              className="terminal-input font-mono"
              value={form.maturity_date}
              onChange={(e) => setForm({ ...form, maturity_date: e.target.value })}
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Valuation Date</label>
            <input
              type="date"
              className="terminal-input font-mono"
              value={form.valuation_date}
              onChange={(e) => setForm({ ...form, valuation_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Last Traded Price</label>
            <input
              type="number"
              step="any"
              className="terminal-input font-mono"
              value={form.last_traded_price}
              onChange={(e) => setForm({ ...form, last_traded_price: e.target.value })}
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Last Traded Date</label>
            <input
              type="date"
              className="terminal-input font-mono"
              value={form.last_traded_date}
              onChange={(e) => setForm({ ...form, last_traded_date: e.target.value })}
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Observed YTM (%)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input font-mono"
              value={form.yield_to_maturity_pct}
              onChange={(e) => setForm({ ...form, yield_to_maturity_pct: e.target.value })}
              placeholder="Blank if illiquid"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Market Reference Rate (%)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input font-mono"
              value={form.market_reference_rate_pct}
              onChange={(e) => setForm({ ...form, market_reference_rate_pct: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Credit Spread (bps)</label>
            <input
              type="number"
              step="1"
              className="terminal-input font-mono"
              value={form.credit_spread_bps}
              onChange={(e) => setForm({ ...form, credit_spread_bps: e.target.value })}
              placeholder="Blank if missing"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Liquidity Tier</label>
            <select
              className="terminal-input"
              value={form.liquidity_indicator}
              onChange={(e) => setForm({ ...form, liquidity_indicator: e.target.value })}
            >
              <option>High</option>
              <option>Medium</option>
              <option>Low</option>
              <option>Illiquid</option>
            </select>
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Liquidity Score (0–1)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              className="terminal-input font-mono"
              value={form.liquidity_score}
              onChange={(e) => setForm({ ...form, liquidity_score: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Historical Trade Count</label>
            <input
              type="number"
              min="0"
              className="terminal-input font-mono"
              value={form.num_historical_trades}
              onChange={(e) => setForm({ ...form, num_historical_trades: e.target.value })}
            />
          </div>

          <div className="sm:col-span-3 pt-3 border-t border-slate-800 flex justify-end">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold text-sm shadow-lg shadow-sky-900/30 transition-colors disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              {loading ? 'Running Pricing & Conformal Engine...' : 'Calculate Fair Value'}
            </button>
          </div>
        </form>
      </div>

      {/* Illustrative Benchmark Preview Card (explicitly labeled illustrative) */}
      <div className="space-y-4">
        <div className="terminal-card p-5 space-y-3 border-amber-500/30">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" /> Illustrative Template
            </span>
            <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-200 text-[10px] border border-amber-500/30">
              ILLUSTRATIVE ONLY
            </span>
          </div>
          <p className="text-xs text-slate-400 leading-relaxed">
            Reference layout before live calculation. Click <strong className="text-slate-200">Calculate Fair Value</strong> to generate actual backend predictions for <span className="font-mono text-sky-300">BOND-001</span> or any custom bond.
          </p>
          <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3.5 text-xs space-y-1.5 font-mono">
            <div className="flex justify-between">
              <span className="text-slate-400">Bond ID:</span>
              <span className="text-slate-200">BOND-001</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Face Value:</span>
              <span className="text-slate-200">{formatCurrency(10000)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Coupon / Rating:</span>
              <span className="text-slate-200">8.00% · AA</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Illustrative Fair Value:</span>
              <span className="text-amber-300">{formatCurrency(9725)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Illustrative 95% PI:</span>
              <span className="text-slate-300">₹9,650 – ₹9,800</span>
            </div>
          </div>
        </div>

        <div className="terminal-card p-5 space-y-2 text-xs text-slate-400 leading-relaxed">
          <div className="flex items-center gap-1.5 text-slate-200 font-semibold">
            <Info className="w-4 h-4 text-sky-400" /> Statistical Note
          </div>
          <p>
            BondIQ separates <strong className="text-slate-200">point estimation</strong> (trained ML estimator),{' '}
            <strong className="text-slate-200">uncertainty calibration</strong> (normalized split conformal intervals at 90% and 95% coverage), and{' '}
            <strong className="text-slate-200">deterministic DCF pricing</strong> (explicit rate &amp; day-count cash flows).
          </p>
        </div>
      </div>
    </div>
  );
}
