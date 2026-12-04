import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';

const INITIAL_FORM = {
  bond_id: '',
  issuer_name: '',
  bond_type: 'Corporate',
  face_value: 10000,
  coupon_rate_pct: 8.0,
  coupon_frequency: 'Semiannual',
  day_count: 'Actual/Actual',
  issue_date: '2023-01-15',
  maturity_date: '2030-01-15',
  credit_rating: 'AA',
  currency: 'INR',
  last_traded_price: '',
  last_traded_date: '',
  yield_to_maturity_pct: '',
  market_reference_rate_pct: '6.85',
  credit_spread_bps: '',
  liquidity_indicator: 'Low',
};

export default function BondFormModal({ isOpen, initialBond, onClose, onSave }) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const isEdit = Boolean(initialBond);

  useEffect(() => {
    if (initialBond) {
      setForm({
        bond_id: initialBond.bond_id,
        issuer_name: initialBond.issuer_name,
        bond_type: initialBond.bond_type,
        face_value: initialBond.face_value,
        coupon_rate_pct: Number((initialBond.coupon_rate * 100).toFixed(4)),
        coupon_frequency: initialBond.coupon_frequency,
        day_count: initialBond.day_count,
        issue_date: initialBond.issue_date,
        maturity_date: initialBond.maturity_date,
        credit_rating: initialBond.credit_rating,
        currency: initialBond.currency,
        last_traded_price: initialBond.last_traded_price ?? '',
        last_traded_date: initialBond.last_traded_date ?? '',
        yield_to_maturity_pct:
          initialBond.yield_to_maturity !== null && initialBond.yield_to_maturity !== undefined
            ? Number((initialBond.yield_to_maturity * 100).toFixed(4))
            : '',
        market_reference_rate_pct:
          initialBond.market_reference_rate !== null &&
          initialBond.market_reference_rate !== undefined
            ? Number((initialBond.market_reference_rate * 100).toFixed(4))
            : '',
        credit_spread_bps:
          initialBond.credit_spread !== null && initialBond.credit_spread !== undefined
            ? Number((initialBond.credit_spread * 10000).toFixed(1))
            : '',
        liquidity_indicator: initialBond.liquidity_indicator,
      });
    } else {
      setForm(INITIAL_FORM);
    }
    setError('');
  }, [initialBond, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.bond_id.trim() || !form.issuer_name.trim()) {
      setError('Bond ID and Issuer Name are required.');
      return;
    }
    if (form.maturity_date <= form.issue_date) {
      setError('Maturity date must be strictly after issue date.');
      return;
    }

    const payload = {
      bond_id: form.bond_id.trim(),
      issuer_name: form.issuer_name.trim(),
      bond_type: form.bond_type,
      face_value: Number(form.face_value),
      coupon_rate: Number(form.coupon_rate_pct) / 100,
      coupon_frequency: form.coupon_frequency,
      day_count: form.day_count,
      issue_date: form.issue_date,
      maturity_date: form.maturity_date,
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
      is_synthetic: false,
      data_source: 'manual_entry',
    };

    setSubmitting(true);
    try {
      await onSave(payload, isEdit);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save bond.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="terminal-card w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <h3 className="text-base font-semibold text-white">
            {isEdit ? `Edit Bond — ${form.bond_id}` : 'Add New Fixed-Income Instrument'}
          </h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Bond ID *</label>
            <input
              className="terminal-input"
              value={form.bond_id}
              disabled={isEdit}
              onChange={(e) => setForm({ ...form, bond_id: e.target.value })}
              placeholder="e.g. CORP-2031-A"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Issuer Name *</label>
            <input
              className="terminal-input"
              value={form.issuer_name}
              onChange={(e) => setForm({ ...form, issuer_name: e.target.value })}
              placeholder="Issuer Name"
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
              className="terminal-input"
              value={form.credit_rating}
              onChange={(e) => setForm({ ...form, credit_rating: e.target.value })}
              placeholder="AAA, AA, BBB, NR..."
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Face Value</label>
            <input
              type="number"
              step="any"
              className="terminal-input"
              value={form.face_value}
              onChange={(e) => setForm({ ...form, face_value: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Coupon Rate (%)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input"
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
              className="terminal-input"
              value={form.issue_date}
              onChange={(e) => setForm({ ...form, issue_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Maturity Date</label>
            <input
              type="date"
              className="terminal-input"
              value={form.maturity_date}
              onChange={(e) => setForm({ ...form, maturity_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Last Traded Price</label>
            <input
              type="number"
              step="any"
              className="terminal-input"
              value={form.last_traded_price}
              onChange={(e) => setForm({ ...form, last_traded_price: e.target.value })}
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Last Traded Date</label>
            <input
              type="date"
              className="terminal-input"
              value={form.last_traded_date}
              onChange={(e) => setForm({ ...form, last_traded_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">YTM (% if observed)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input"
              value={form.yield_to_maturity_pct}
              onChange={(e) => setForm({ ...form, yield_to_maturity_pct: e.target.value })}
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Market Reference Rate (%)</label>
            <input
              type="number"
              step="0.01"
              className="terminal-input"
              value={form.market_reference_rate_pct}
              onChange={(e) => setForm({ ...form, market_reference_rate_pct: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Credit Spread (bps)</label>
            <input
              type="number"
              step="1"
              className="terminal-input"
              value={form.credit_spread_bps}
              onChange={(e) => setForm({ ...form, credit_spread_bps: e.target.value })}
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="block text-slate-400 mb-1">Liquidity Indicator</label>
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

          <div className="sm:col-span-2 flex justify-end gap-2 pt-3 border-t border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium disabled:opacity-50"
            >
              {submitting ? 'Saving...' : isEdit ? 'Update Bond' : 'Create Bond'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
