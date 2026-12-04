const API_BASE = import.meta.env.VITE_API_BASE || '';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const message = data?.detail || data?.message || `HTTP ${res.status}`;
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return data;
}

export const api = {
  getHealth: () => request('/api/health'),
  getOverview: () => request('/api/overview'),
  getBonds: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/bonds${suffix}`);
  },
  getBond: (bondId) => request(`/api/bonds/${encodeURIComponent(bondId)}`),
  createBond: (payload) =>
    request('/api/bonds', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateBond: (bondId, payload) =>
    request(`/api/bonds/${encodeURIComponent(bondId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteBond: (bondId) =>
    request(`/api/bonds/${encodeURIComponent(bondId)}`, {
      method: 'DELETE',
    }),
  uploadBondsCsv: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/bonds/upload', {
      method: 'POST',
      body: fd,
    });
  },
  calculateValuation: (payload) =>
    request('/api/valuation/calculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  calculateBatchValuation: (payload) =>
    request('/api/valuation/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getValuationReport: (valuationId) =>
    request(`/api/valuation/${encodeURIComponent(valuationId)}`),
  getModelPerformance: () => request('/api/models/performance'),
  getModelComparison: () => request('/api/models/comparison'),
};

export function formatCurrency(val, currency = 'INR') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  const symbol = currency === 'USD' ? '$' : currency === 'EUR' ? '€' : '₹';
  return `${symbol}${Number(val).toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}
