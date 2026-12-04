import React from 'react';
import {
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export default function ActualVsPredChart({ points = [] }) {
  const vals = points.flatMap((p) => [p.actual, p.predicted]);
  const minVal = vals.length ? Math.floor(Math.min(...vals) - 2) : 70;
  const maxVal = vals.length ? Math.ceil(Math.max(...vals) + 2) : 130;

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 12, right: 20, bottom: 12, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis
            type="number"
            dataKey="actual"
            name="Actual (%)"
            domain={[minVal, maxVal]}
            stroke="#94a3b8"
            fontSize={11}
            unit="%"
          />
          <YAxis
            type="number"
            dataKey="predicted"
            name="Predicted (%)"
            domain={[minVal, maxVal]}
            stroke="#94a3b8"
            fontSize={11}
            unit="%"
          />
          <Tooltip
            cursor={{ strokeDasharray: '3 3' }}
            contentStyle={{
              backgroundColor: '#0f172a',
              borderColor: '#334155',
              color: '#f8fafc',
              fontSize: '12px',
            }}
            formatter={(value, name) => [`${Number(value).toFixed(2)}%`, name]}
          />
          <ReferenceLine
            segment={[
              { x: minVal, y: minVal },
              { x: maxVal, y: maxVal },
            ]}
            stroke="#38bdf8"
            strokeDasharray="4 4"
          />
          <Scatter name="Test Bonds" data={points}>
            {points.map((pt, idx) => (
              <Cell
                key={idx}
                fill={pt.covered_95 ? '#10b981' : '#ef4444'}
                fillOpacity={0.8}
              />
            ))}
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}
