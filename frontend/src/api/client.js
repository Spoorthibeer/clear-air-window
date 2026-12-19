const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '');

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  getHealth: () => request('/health'),
  getGrounds: () => request('/grounds'),
  searchPlaces: (q) => request(`/search?q=${encodeURIComponent(q)}`),
  compareGrounds: (payload) =>
    request('/compare', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAlerts: () => request('/alerts'),
  createAlert: (payload) =>
    request('/alerts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteAlert: (alertId) =>
    request(`/alerts/${encodeURIComponent(alertId)}`, {
      method: 'DELETE',
    }),
};
