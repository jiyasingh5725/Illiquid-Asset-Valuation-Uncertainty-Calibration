import React from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  FileSpreadsheet,
  HelpCircle,
  ShieldCheck,
} from 'lucide-react';
import { formatCurrency } from '../services/api';

export default function ReportPage({ report, onGoToValuation }) {
  if (!report) {
    return (
      <div className="terminal-card p-10 text-center space-y-3">
        <FileSpreadsheet className="w-10 h-10 text-sky-400 mx-auto" />
        <h2 className="text-lg font-semibold text-white">No Valuation Report Loaded</h2>
        <p className="text-sm text-slate-400 max-w-md mx-auto">
          Run a fair-value calculation on the Bond Valuation page or click any recent valuation from Overview.
        </p>
        <button
          onClick={onGoToValuation}
          className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-medium"
        >
          Go to Bond Valuation
        </button>
      </div>
    );
  }

  const c = report.currency || 'INR';
  const info = report.bond_info;
  const unc = report.uncertainty_analysis;
  const exp = report.model_explanation;
  const fin = report.financial_valuation;
  const perf = report.model_performance;

  const span95 = Math.max(report.interval_95_upper - report.interval_95_lower, 1);
  const pos90Left = ((report.interval_90_lower - report.interval_95_lower) / span95) * 100;
  const pos90Width = ((report.interval_90_upper - report.interval_90_lower) / span95) * 100;
  const posPoint = ((report.estimated_fair_value - report.interval_95_lower) / span95) * 100;

  return (
    <div className="space-y-6">
      {/* Report Header */}
      <div className="terminal-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 border-sky-500/30">
        <div>
          <div className="text-xs font-mono uppercase tracking-widest text-sky-400">
            BONDIQ – VALUATION REPORT · {report.valuation_id}
          </div>
          <h1 className="text-xl font-bold text-white mt-1">
            {info.bond_id} — {info.issuer_name}
          </h1>
          <div className="text-xs text-slate-400 mt-1">
            Valuation Date: <span className="font-mono text-slate-200">{report.valuation_date}</span> ·{' '}
            {report.is_synthetic_input ? (
              <span className="text-amber-300 font-medium">Simulated Synthetic Instrument</span>
            ) : (
              <span className="text-emerald-300 font-medium">User / Uploaded Instrument</span>
            )}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <span
            className={`px-3 py-1 rounded-full text-xs font-medium border ${
              unc.calibration_status === 'CALIBRATED'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : 'bg-rose-500/15 text-rose-300 border-rose-500/30'
            }`}
          >
            {unc.calibration_status}
          </span>
          <span
            className={`px-3 py-1 rounded-full text-xs font-medium border ${
              unc.ood_flag
                ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                : 'bg-sky-500/15 text-sky-300 border-sky-500/30'
            }`}
          >
            {unc.ood_flag ? 'OOD WARNING' : 'IN-DISTRIBUTION'}
          </span>
        </div>
      </div>

      {/* Sections A & B */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* A. Estimated Fair Value */}
        <div className="terminal-card p-5 space-y-4">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            A. Estimated Fair Value
          </h2>
          <div className="grid grid-cols-3 gap-3">
            <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3.5">
              <div className="text-[11px] text-slate-400">Est. Price / Bond</div>
              <div className="text-xl font-bold font-mono text-emerald-300 mt-1">
                {formatCurrency(report.estimated_fair_value, c)}
              </div>
            </div>
            <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3.5">
              <div className="text-[11px] text-slate-400">Face Value</div>
              <div className="text-xl font-bold font-mono text-white mt-1">
                {formatCurrency(report.face_value, c)}
              </div>
            </div>
            <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3.5">
              <div className="text-[11px] text-slate-400">% of Face Value</div>
              <div className="text-xl font-bold font-mono text-sky-300 mt-1">
                {report.estimated_price_pct.toFixed(2)}%
              </div>
            </div>
          </div>
          <div className="text-xs text-slate-400">
            Quantile Regression Median Check:{' '}
            <span className="font-mono text-slate-200">
              {formatCurrency(report.quantile_median_price, c)}
            </span>
          </div>
        </div>

        {/* B. Prediction Intervals */}
        <div className="terminal-card p-5 space-y-4">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            B. Prediction Intervals (Normalized Split Conformal)
          </h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
              <div className="text-slate-400">90% Prediction Interval</div>
              <div className="font-mono text-sm font-semibold text-sky-300 mt-1">
                {formatCurrency(report.interval_90_lower, c)} –{' '}
                {formatCurrency(report.interval_90_upper, c)}
              </div>
              <div className="text-slate-500 mt-0.5 font-mono">
                Width: {formatCurrency(report.interval_90_width, c)}
              </div>
            </div>
            <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
              <div className="text-slate-400">95% Prediction Interval</div>
              <div className="font-mono text-sm font-semibold text-amber-300 mt-1">
                {formatCurrency(report.interval_95_lower, c)} –{' '}
                {formatCurrency(report.interval_95_upper, c)}
              </div>
              <div className="text-slate-500 mt-0.5 font-mono">
                Width: {formatCurrency(report.interval_95_width, c)}
              </div>
            </div>
          </div>

          {/* Visual Range Bar */}
          <div className="space-y-1.5 pt-1">
            <div className="relative h-4 bg-amber-500/20 border border-amber-500/40 rounded-full overflow-hidden">
              <div
                className="absolute top-0 bottom-0 bg-sky-500/35 border-x border-sky-400"
                style={{ left: `${pos90Left}%`, width: `${pos90Width}%` }}
              />
              <div
                className="absolute top-0 bottom-0 w-1 bg-emerald-400"
                style={{ left: `${Math.min(Math.max(posPoint, 1), 99)}%` }}
              />
            </div>
            <div className="flex justify-between text-[11px] font-mono text-slate-400">
              <span>95% Low: {formatCurrency(report.interval_95_lower, c)}</span>
              <span className="text-emerald-300">Point: {formatCurrency(report.estimated_fair_value, c)}</span>
              <span>95% High: {formatCurrency(report.interval_95_upper, c)}</span>
            </div>
          </div>

          <p className="text-[11px] text-slate-400 leading-relaxed">
            {unc.statistical_disclaimer}
          </p>
        </div>
      </div>

      {/* Sections C & D */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* C. Bond Information */}
        <div className="terminal-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            C. Bond Information
          </h2>
          <div className="grid grid-cols-2 gap-y-2 gap-x-4 text-xs">
            <div className="text-slate-400">Issuer</div>
            <div className="font-medium text-white text-right">{info.issuer_name}</div>
            <div className="text-slate-400">Bond ID / Type</div>
            <div className="font-mono text-slate-200 text-right">
              {info.bond_id} · {info.bond_type}
            </div>
            <div className="text-slate-400">Coupon Rate &amp; Freq</div>
            <div className="font-mono text-slate-200 text-right">
              {info.coupon_rate_pct}% · {info.coupon_frequency} ({info.day_count})
            </div>
            <div className="text-slate-400">Maturity Date</div>
            <div className="font-mono text-slate-200 text-right">
              {info.maturity_date} ({info.remaining_maturity_years} yrs)
            </div>
            <div className="text-slate-400">Credit Rating</div>
            <div className="font-mono text-slate-200 text-right">{info.credit_rating}</div>
            <div className="text-slate-400">Last Traded Price</div>
            <div className="font-mono text-slate-200 text-right">
              {info.last_traded_price ? formatCurrency(info.last_traded_price, c) : 'Not Observed'}
            </div>
            <div className="text-slate-400">Last Traded Date</div>
            <div className="font-mono text-slate-200 text-right">{info.last_traded_recency}</div>
          </div>
        </div>

        {/* D. Uncertainty Analysis */}
        <div className="terminal-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            D. Uncertainty Analysis
          </h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
              <div className="text-slate-400">Liquidity Assessment</div>
              <div className="font-semibold text-white mt-0.5">
                {unc.liquidity_indicator} (score {unc.liquidity_score})
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
              <div className="text-slate-400">Data Availability</div>
              <div className="font-semibold text-amber-300 mt-0.5">{unc.data_availability}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
              <div className="text-slate-400">Model Reliability</div>
              <div className="font-semibold text-sky-300 mt-0.5">{unc.model_reliability}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
              <div className="text-slate-400">OOD Distance / Threshold</div>
              <div className="font-mono text-slate-200 mt-0.5">
                {unc.ood_score} / {unc.ood_threshold}
              </div>
            </div>
          </div>

          {unc.warnings?.length > 0 && (
            <div className="space-y-1.5 pt-1">
              {unc.warnings.map((w, idx) => (
                <div
                  key={idx}
                  className="flex items-start gap-2 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/25 text-amber-200 text-xs"
                >
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}
          {unc.ood_reasons?.length > 0 && (
            <div className="space-y-1.5">
              {unc.ood_reasons.map((r, idx) => (
                <div
                  key={idx}
                  className="flex items-start gap-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs"
                >
                  <AlertOctagon className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{r}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Section E: Model Explanation */}
      <div className="terminal-card p-5 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            E. Model Explanation ({exp.attribution_method})
          </h2>
          <span className="text-[11px] text-slate-400 flex items-center gap-1">
            <HelpCircle className="w-3.5 h-3.5" /> Model association only — not causal proof
          </span>
        </div>

        <p className="text-sm text-slate-200 leading-relaxed bg-slate-950/60 border border-slate-800 rounded-lg p-4">
          {exp.narrative}
        </p>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Influential Factors */}
          <div className="space-y-2.5">
            <div className="text-xs font-semibold text-slate-300">Most Influential Factors</div>
            <div className="space-y-2">
              {(exp.influential_factors || []).map((f) => {
                const maxAbs = Math.max(
                  ...(exp.influential_factors || []).map((x) => x.abs_impact),
                  0.01
                );
                const widthPct = Math.min(100, (f.abs_impact / maxAbs) * 100);
                return (
                  <div key={f.feature} className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-300">{f.display_name}</span>
                      <span
                        className={`font-mono ${
                          f.impact_pct_of_face >= 0 ? 'text-emerald-300' : 'text-rose-300'
                        }`}
                      >
                        {f.impact_pct_of_face >= 0 ? '+' : ''}
                        {f.impact_pct_of_face.toFixed(3)}%
                      </span>
                    </div>
                    <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          f.impact_pct_of_face >= 0 ? 'bg-emerald-500' : 'bg-rose-500'
                        }`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* What-if Sensitivities */}
          <div className="space-y-2.5">
            <div className="text-xs font-semibold text-slate-300">
              Sensitivity Under Alternative Assumptions
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-1.5">Scenario</th>
                    <th className="py-1.5 text-right">Est. Price</th>
                    <th className="py-1.5 text-right">Delta</th>
                    <th className="py-1.5 text-right">95% Width</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {(exp.sensitivity_analysis || []).map((s) => (
                    <tr key={s.scenario}>
                      <td className="py-2 font-sans text-slate-300">{s.scenario}</td>
                      <td className="py-2 text-right text-slate-200">
                        {formatCurrency(s.estimated_price, c)}
                      </td>
                      <td
                        className={`py-2 text-right ${
                          s.delta_price >= 0 ? 'text-emerald-300' : 'text-rose-300'
                        }`}
                      >
                        {s.delta_price >= 0 ? '+' : ''}
                        {formatCurrency(s.delta_price, c)}
                      </td>
                      <td className="py-2 text-right text-amber-300">
                        {formatCurrency(s.interval_95_width, c)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Comparable Bonds */}
        <div className="space-y-2">
          <div className="text-xs font-semibold text-slate-300">
            Comparable Reference Bonds (Synthetic Catalog Pool)
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 px-2">Bond ID</th>
                  <th className="py-2 px-2">Issuer</th>
                  <th className="py-2 px-2">Rating</th>
                  <th className="py-2 px-2 text-right">Coupon</th>
                  <th className="py-2 px-2 text-right">Rem. Mat</th>
                  <th className="py-2 px-2">Liquidity</th>
                  <th className="py-2 px-2 text-right">Last Price %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(exp.comparable_bonds || []).map((cb) => (
                  <tr key={cb.bond_id}>
                    <td className="py-2 px-2 font-mono text-sky-300">{cb.bond_id}</td>
                    <td className="py-2 px-2 text-slate-300">{cb.issuer_name}</td>
                    <td className="py-2 px-2 font-mono">{cb.credit_rating}</td>
                    <td className="py-2 px-2 text-right font-mono">{cb.coupon_rate_pct}%</td>
                    <td className="py-2 px-2 text-right font-mono">
                      {cb.remaining_maturity_years}y
                    </td>
                    <td className="py-2 px-2">{cb.liquidity_indicator}</td>
                    <td className="py-2 px-2 text-right font-mono">
                      {cb.last_traded_price_pct !== null ? `${cb.last_traded_price_pct}%` : 'Missing'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Assumptions */}
        <div className="space-y-1.5">
          <div className="text-xs font-semibold text-slate-300">Important Valuation Assumptions</div>
          <ul className="list-disc list-inside text-xs text-slate-400 space-y-1">
            {(exp.important_assumptions || []).map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Sections F & G */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* F. Financial Valuation */}
        <div className="terminal-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider">
            F. Financial Valuation (Deterministic DCF)
          </h2>
          <div className="grid grid-cols-2 gap-y-2 text-xs">
            <div className="text-slate-400">Theoretical Clean Price</div>
            <div className="font-mono text-right text-white">
              {fin.theoretical_clean_price !== null
                ? formatCurrency(fin.theoretical_clean_price, c)
                : 'Not Computed (Rate Missing)'}
            </div>
            <div className="text-slate-400">Theoretical Dirty Price</div>
            <div className="font-mono text-right text-slate-300">
              {fin.theoretical_dirty_price !== null
                ? formatCurrency(fin.theoretical_dirty_price, c)
                : '—'}
            </div>
            <div className="text-slate-400">Accrued Interest</div>
            <div className="font-mono text-right text-slate-300">
              {fin.accrued_interest !== null ? formatCurrency(fin.accrued_interest, c) : '—'}
            </div>
            <div className="text-slate-400">ML Estimated Fair Value</div>
            <div className="font-mono text-right text-emerald-300 font-semibold">
              {formatCurrency(fin.ml_estimated_fair_value, c)}
            </div>
            <div className="text-slate-400">Difference (ML − Theoretical)</div>
            <div className="font-mono text-right text-amber-300">
              {fin.difference_ml_minus_theoretical !== null
                ? `${formatCurrency(fin.difference_ml_minus_theoretical, c)} (${fin.difference_pct}%)`
                : '—'}
            </div>
            <div className="text-slate-400">Modified Duration / DV01</div>
            <div className="font-mono text-right text-slate-300">
              {fin.modified_duration !== null
                ? `${fin.modified_duration} yrs · ${formatCurrency(fin.dv01, c)}`
                : '—'}
            </div>
          </div>
        </div>

        {/* G. Model Performance */}
        <div className="terminal-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-sky-300 uppercase tracking-wider flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-emerald-400" /> G. Model Performance (Held-Out Test)
          </h2>
          <div className="grid grid-cols-2 gap-y-2 text-xs">
            <div className="text-slate-400">Selected Model</div>
            <div className="font-mono text-right text-sky-300">{perf.selected_model}</div>
            <div className="text-slate-400">MAE (% of Face)</div>
            <div className="font-mono text-right text-white">{perf.mae_pct_of_face}%</div>
            <div className="text-slate-400">RMSE (% of Face)</div>
            <div className="font-mono text-right text-white">{perf.rmse_pct_of_face}%</div>
            <div className="text-slate-400">R² Score</div>
            <div className="font-mono text-right text-emerald-300">{perf.r2}</div>
            <div className="text-slate-400">Empirical 90% Coverage</div>
            <div className="font-mono text-right text-emerald-300">
              {(perf.empirical_coverage_90 * 100).toFixed(2)}%
            </div>
            <div className="text-slate-400">Empirical 95% Coverage</div>
            <div className="font-mono text-right text-emerald-300">
              {(perf.empirical_coverage_95 * 100).toFixed(2)}%
            </div>
            <div className="text-slate-400">Mean 95% Interval Width</div>
            <div className="font-mono text-right text-amber-300">{perf.mean_width_95_pct}%</div>
          </div>
          <p className="text-[11px] text-slate-400 pt-1 leading-relaxed">
            {perf.synthetic_data_note}
          </p>
        </div>
      </div>
    </div>
  );
}
