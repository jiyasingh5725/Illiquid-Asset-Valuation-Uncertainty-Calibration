import React from 'react';
import { Award, CheckCircle2, Info } from 'lucide-react';
import ActualVsPredChart from '../charts/ActualVsPredChart';
import CalibrationCoverageChart from '../charts/CalibrationCoverageChart';
import IntervalWidthChart from '../charts/IntervalWidthChart';
import ResidualDistChart from '../charts/ResidualDistChart';

export default function ModelPerformancePage({ performance }) {
  if (!performance) {
    return (
      <div className="terminal-card p-8 text-center text-slate-400 text-sm">
        Loading model evaluation &amp; calibration metrics...
      </div>
    );
  }

  const ds = performance.dataset_summary || {};
  const cal = performance.calibration_diagnostics || {};
  const overall = cal.overall || {};
  const qr = performance.quantile_regression_metrics || {};

  return (
    <div className="space-y-6">
      {/* Disclaimer */}
      <div className="terminal-card p-4 border-amber-500/30 bg-amber-500/5 flex items-start gap-3 text-xs text-amber-200">
        <Info className="w-4 h-4 shrink-0 mt-0.5 text-amber-300" />
        <div>
          <strong>Held-Out Synthetic Evaluation:</strong> {ds.synthetic_disclaimer} Split:{' '}
          <span className="font-mono">
            Train={ds.train_rows} ({ds.train_bonds} bonds), Cal={ds.calibration_rows} ({ds.calibration_bonds} bonds), Test={ds.test_rows} ({ds.test_bonds} bonds)
          </span>
          . Zero bond overlap across splits.
        </div>
      </div>

      {/* Calibration KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="terminal-card p-4">
          <div className="text-xs text-slate-400">Selected Model</div>
          <div className="text-lg font-bold text-sky-300 mt-1 flex items-center gap-1.5">
            <Award className="w-4 h-4" /> {performance.selected_model}
          </div>
          <div className="text-xs text-slate-400 mt-1 font-mono">
            Test R² = {performance.best_model_test_metrics?.r2}
          </div>
        </div>
        <div className="terminal-card p-4">
          <div className="text-xs text-slate-400">90% Conformal Coverage</div>
          <div className="text-2xl font-bold font-mono text-emerald-300 mt-1">
            {(overall.empirical_coverage_90 * 100).toFixed(2)}%
          </div>
          <div className="text-xs text-slate-400 mt-1 font-mono">
            Mean Width: {overall.mean_width_90}% of face
          </div>
        </div>
        <div className="terminal-card p-4">
          <div className="text-xs text-slate-400">95% Conformal Coverage</div>
          <div className="text-2xl font-bold font-mono text-emerald-300 mt-1">
            {(overall.empirical_coverage_95 * 100).toFixed(2)}%
          </div>
          <div className="text-xs text-slate-400 mt-1 font-mono">
            Mean Width: {overall.mean_width_95}% of face
          </div>
        </div>
        <div className="terminal-card p-4">
          <div className="text-xs text-slate-400">Quantile Reg Pinball Loss</div>
          <div className="text-2xl font-bold font-mono text-white mt-1">
            {qr.mean_pinball_loss}
          </div>
          <div className="text-xs text-slate-400 mt-1 font-mono">
            Raw QR 95% Cov: {qr.qr_empirical_coverage_95 ? (qr.qr_empirical_coverage_95 * 100).toFixed(1) : '—'}%
          </div>
        </div>
      </div>

      {/* Scatter + Residual Histogram */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="terminal-card p-5 space-y-2">
          <h3 className="text-sm font-semibold text-white">
            Actual vs Predicted Price (% of Face) — Held-Out Test Set
          </h3>
          <p className="text-xs text-slate-400">
            Green = within 95% conformal interval; Red = outside 95% interval.
          </p>
          <ActualVsPredChart points={performance.test_scatter || []} />
        </div>

        <div className="terminal-card p-5 space-y-2">
          <h3 className="text-sm font-semibold text-white">Residual Distribution (Actual − Predicted)</h3>
          <p className="text-xs text-slate-400">
            Out-of-sample pricing errors (% of face value) across unseen bonds.
          </p>
          <ResidualDistChart bins={performance.residual_histogram || []} />
        </div>
      </div>

      {/* Calibration Curve + Stratified Interval Width */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="terminal-card p-5 space-y-2">
          <h3 className="text-sm font-semibold text-white">
            Conformal Calibration Curve (Nominal vs Empirical Coverage)
          </h3>
          <p className="text-xs text-slate-400">
            Evaluated on strictly held-out test observations across 50%–95% targets.
          </p>
          <CalibrationCoverageChart curve={cal.calibration_curve || []} />
        </div>

        <div className="terminal-card p-5 space-y-2">
          <h3 className="text-sm font-semibold text-white">
            Adaptive Interval Width by Liquidity Tier
          </h3>
          <p className="text-xs text-slate-400">
            Normalized conformal intervals automatically widen for illiquid instruments.
          </p>
          <IntervalWidthChart stratified={cal.stratified_by_liquidity || []} />
        </div>
      </div>

      {/* Model Comparison Table */}
      <div className="terminal-card p-5 space-y-3">
        <h3 className="text-sm font-semibold text-white">
          Model Comparison Table (GroupKFold CV &amp; Held-Out Test)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 uppercase tracking-wider">
                <th className="py-2.5 px-3">Model</th>
                <th className="py-2.5 px-3 text-right">CV MAE</th>
                <th className="py-2.5 px-3 text-right">CV RMSE</th>
                <th className="py-2.5 px-3 text-right">Test MAE</th>
                <th className="py-2.5 px-3 text-right">Test RMSE</th>
                <th className="py-2.5 px-3 text-right">Test R²</th>
                <th className="py-2.5 px-3 text-right">Test MAPE</th>
                <th className="py-2.5 px-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono">
              {(performance.model_comparison || []).map((row) => (
                <tr
                  key={row.model_name}
                  className={row.is_selected ? 'bg-sky-500/10' : ''}
                >
                  <td className="py-2.5 px-3 font-sans font-medium text-slate-200">
                    {row.model_name}
                  </td>
                  <td className="py-2.5 px-3 text-right text-slate-400">
                    {row.cv_mae !== null ? row.cv_mae.toFixed(4) : '—'}
                  </td>
                  <td className="py-2.5 px-3 text-right text-slate-400">
                    {row.cv_rmse !== null ? row.cv_rmse.toFixed(4) : '—'}
                  </td>
                  <td className="py-2.5 px-3 text-right text-white">{row.test_mae.toFixed(4)}</td>
                  <td className="py-2.5 px-3 text-right text-white">{row.test_rmse.toFixed(4)}</td>
                  <td className="py-2.5 px-3 text-right text-emerald-300">
                    {row.test_r2.toFixed(4)}
                  </td>
                  <td className="py-2.5 px-3 text-right text-slate-300">
                    {row.test_mape_pct.toFixed(2)}%
                  </td>
                  <td className="py-2.5 px-3 text-center font-sans">
                    {row.is_selected ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[11px]">
                        <CheckCircle2 className="w-3 h-3" /> Selected
                      </span>
                    ) : row.is_baseline ? (
                      <span className="text-slate-500 text-[11px]">Baseline</span>
                    ) : (
                      <span className="text-slate-400 text-[11px]">Evaluated</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
