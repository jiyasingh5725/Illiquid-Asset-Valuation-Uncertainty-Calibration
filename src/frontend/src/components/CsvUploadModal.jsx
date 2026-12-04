import React, { useState } from 'react';
import { Download, Upload, X } from 'lucide-react';

const SAMPLE_CSV = `bond_id,issuer_name,bond_type,face_value,coupon_rate,coupon_frequency,day_count,issue_date,maturity_date,credit_rating,currency,last_traded_price,last_traded_date,yield_to_maturity,market_reference_rate,credit_spread,liquidity_indicator
USER-101,Horizon Power Ltd,Infrastructure,10000,0.0825,Semiannual,30/360,2023-06-01,2030-06-01,AA-,INR,9810,2026-06-15,,0.0695,0.0115,Low
USER-102,Crestline Logistics,Corporate,10000,0.0940,Annual,Actual/365,2024-01-15,2029-01-15,BBB+,INR,9540,2026-03-10,,0.0680,0.0245,Illiquid
`;

export default function CsvUploadModal({ isOpen, onClose, onUpload }) {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const downloadTemplate = () => {
    const blob = new Blob([SAMPLE_CSV], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'bondiq_upload_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a CSV file first.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      const res = await onUpload(file);
      setResult(res);
    } catch (err) {
      setError(err.message || 'CSV upload failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="terminal-card w-full max-w-xl p-6 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <h3 className="text-base font-semibold text-white">Upload Bonds via CSV</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="text-xs text-slate-400 leading-relaxed">
          Required columns: <span className="font-mono text-slate-200">bond_id, issuer_name, face_value, coupon_rate, issue_date, maturity_date</span>.
          Coupon rates and yields must be decimals (e.g., <span className="font-mono">0.08</span> for 8%).
        </p>

        <button
          type="button"
          onClick={downloadTemplate}
          className="inline-flex items-center gap-1.5 text-xs text-sky-400 hover:text-sky-300"
        >
          <Download className="w-3.5 h-3.5" /> Download Sample CSV Template
        </button>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        {result && (
          <div className="p-3 rounded-lg bg-slate-900 border border-slate-700 text-xs space-y-2">
            <div className="flex gap-4">
              <span className="text-emerald-400">Inserted: {result.uploaded_count}</span>
              <span className="text-sky-400">Updated: {result.updated_count}</span>
              <span className="text-rose-400">Rejected: {result.rejected_count}</span>
            </div>
            {result.errors?.length > 0 && (
              <div className="max-h-28 overflow-y-auto text-rose-300 space-y-1">
                {result.errors.map((err, i) => (
                  <div key={i}>
                    Row {err.row} ({err.bond_id || 'N/A'}): {err.error}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-300 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-slate-800 file:text-slate-200 hover:file:bg-slate-700"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium disabled:opacity-50"
            >
              <Upload className="w-3.5 h-3.5" /> {loading ? 'Uploading...' : 'Validate & Import'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
