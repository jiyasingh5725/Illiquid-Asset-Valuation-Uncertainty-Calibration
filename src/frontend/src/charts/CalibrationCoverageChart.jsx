import React from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export default function CalibrationCoverageChart({ curve = [] }) {
  const formatted = curve.map((pt) => ({
    nominal: Math.round(pt.nominal_coverage * 100),
    nominalLine: Math.round(pt.nominal_coverage * 100),
    empirical: Number((pt.empirical_coverage * 100).toFixed(2)),
  }));

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={formatted} margin={{ top: 12, right: 20, left: -8, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="nominal" stroke="#94a3b8" fontSize={11} unit="%" />
          <YAxis stroke="#94a3b8" fontSize={11} domain={[40, 100]} unit="%" />
          <Tooltip
            contentStyle={{
              backgroundColor: '#0f172a',
              borderColor: '#334155',
              color: '#f8fafc',
              fontSize: '12px',
            }}
            formatter={(val, name) => [`${val}%`, name]}
          />
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Line
            type="monotone"
            dataKey="nominalLine"
            name="Ideal Calibration"
            stroke="#64748b"
            strokeDasharray="4 4"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="empirical"
            name="Empirical Coverage"
            stroke="#10b981"
            strokeWidth={2.5}
            dot={{ r: 4, fill: '#10b981' }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
