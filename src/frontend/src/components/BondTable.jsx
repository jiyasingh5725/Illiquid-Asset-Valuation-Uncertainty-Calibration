import React, { useState } from 'react';
import { Calculator, Edit3, Plus, Search, Trash2, Upload } from 'lucide-react';
import { formatCurrency } from '../services/api';

const LIQ_BADGE = {
  High: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  Medium: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  Low: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  Illiquid: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

export default function BondTable({
  bonds,
  onSearchChange,
  searchValue,
  liquidityFilter,
  onLiquidityFilterChange,
  onValuateBond,
  onEditBond,
  onDeleteBond,
  onOpenCreate,
  onOpenCsv,
}) {
  const [page, setPage] = useState(0);
  const pageSize = 12;
  const totalPages = Math.max(1, Math.ceil(bonds.length / pageSize));
  const safePage = Math.min(page, totalPages - 1);
  const slice = bonds.slice(safePage * pageSize, (safePage + 1) * pageSize);

  return (
    <div className="terminal-card p-5 space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-white">Bond Universe &amp; Market Observations</h2>
          <p className="text-xs text-slate-400">
            Showing {bonds.length} bonds. Synthetic instruments are explicitly tagged.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={onOpenCreate}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> Add Bond
          </button>
          <button
            onClick={onOpenCsv}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-medium transition-colors"
          >
            <Upload className="w-3.5 h-3.5" /> Upload CSV
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={searchValue}
            onChange={(e) => {
              setPage(0);
              onSearchChange(e.target.value);
            }}
            placeholder="Search by Bond ID, Issuer, or Credit Rating..."
            className="terminal-input pl-9"
          />
        </div>
        <select
          value={liquidityFilter}
          onChange={(e) => {
            setPage(0);
            onLiquidityFilterChange(e.target.value);
          }}
          className="terminal-input sm:w-48"
        >
          <option value="">All Liquidity Tiers</option>
          <option value="High">High Liquidity</option>
          <option value="Medium">Medium Liquidity</option>
          <option value="Low">Low Liquidity</option>
          <option value="Illiquid">Illiquid</option>
        </select>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400 uppercase tracking-wider">
              <th className="py-2.5 px-3">Bond ID</th>
              <th className="py-2.5 px-3">Issuer</th>
              <th className="py-2.5 px-3">Type</th>
              <th className="py-2.5 px-3">Rating</th>
              <th className="py-2.5 px-3 text-right">Coupon</th>
              <th className="py-2.5 px-3">Maturity</th>
              <th className="py-2.5 px-3 text-right">Last Price</th>
              <th className="py-2.5 px-3">Liquidity</th>
              <th className="py-2.5 px-3">Source</th>
              <th className="py-2.5 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {slice.map((b) => (
              <tr key={b.bond_id} className="hover:bg-slate-800/35 transition-colors">
                <td className="py-2.5 px-3 font-mono font-semibold text-sky-300">{b.bond_id}</td>
                <td className="py-2.5 px-3 text-slate-200 max-w-[190px] truncate">{b.issuer_name}</td>
                <td className="py-2.5 px-3 text-slate-400">{b.bond_type}</td>
                <td className="py-2.5 px-3 font-mono text-slate-200">{b.credit_rating}</td>
                <td className="py-2.5 px-3 text-right font-mono text-slate-200">
                  {(b.coupon_rate * 100).toFixed(2)}%
                </td>
                <td className="py-2.5 px-3 font-mono text-slate-400">{b.maturity_date}</td>
                <td className="py-2.5 px-3 text-right font-mono text-slate-200">
                  {b.last_traded_price ? formatCurrency(b.last_traded_price, b.currency) : 'Missing'}
                </td>
                <td className="py-2.5 px-3">
                  <span
                    className={`inline-block px-2 py-0.5 rounded border text-[11px] font-medium ${
                      LIQ_BADGE[b.liquidity_indicator] || LIQ_BADGE.Low
                    }`}
                  >
                    {b.liquidity_indicator}
                  </span>
                </td>
                <td className="py-2.5 px-3">
                  {b.is_synthetic ? (
                    <span className="px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25 text-[10px]">
                      Simulated
                    </span>
                  ) : (
                    <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/25 text-[10px]">
                      User
                    </span>
                  )}
                </td>
                <td className="py-2.5 px-3 text-right whitespace-nowrap space-x-1">
                  <button
                    onClick={() => onValuateBond(b)}
                    title="Calculate Fair Value"
                    className="p-1.5 rounded bg-sky-500/15 hover:bg-sky-500/30 text-sky-300 transition-colors"
                  >
                    <Calculator className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => onEditBond(b)}
                    title="Edit Bond"
                    className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => onDeleteBond(b.bond_id)}
                    title="Delete Bond"
                    className="p-1.5 rounded bg-rose-500/10 hover:bg-rose-500/25 text-rose-300 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </td>
              </tr>
            ))}
            {slice.length === 0 && (
              <tr>
                <td colSpan={10} className="py-8 text-center text-slate-500">
                  No matching bonds found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-slate-400 pt-2">
        <span>
          Page {safePage + 1} of {totalPages}
        </span>
        <div className="flex gap-2">
          <button
            disabled={safePage === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            className="px-2.5 py-1 rounded bg-slate-800 disabled:opacity-40 hover:bg-slate-700 text-slate-200"
          >
            Previous
          </button>
          <button
            disabled={safePage >= totalPages - 1}
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            className="px-2.5 py-1 rounded bg-slate-800 disabled:opacity-40 hover:bg-slate-700 text-slate-200"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
