const API_BASE = ''

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  health: () => request('/health'),
  modelsStatus: () => request('/api/models/status'),
  warmupModels: () => request('/api/models/warmup', { method: 'POST' }),
  analyzeText: (text) => request('/api/models/analyze', { method: 'POST', body: JSON.stringify({ text }) }),
  listTickets: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== 'All')
    ).toString()
    return request(`/api/tickets${qs ? `?${qs}` : ''}`)
  },
  createTicket: (payload) => request('/api/tickets', { method: 'POST', body: JSON.stringify(payload) }),
  reviewTicket: (id, payload) =>
    request(`/api/tickets/${id}/review`, { method: 'POST', body: JSON.stringify(payload) }),
  queues: () => request('/api/queues/status'),
  outages: () => request('/api/outages'),
  toggleOutage: (id) => request(`/api/outages/${id}/toggle`, { method: 'POST' }),
  customers: () => request('/api/customers'),
  metrics: () => request('/api/metrics'),
}

export const QUICK_TICKET_PRESETS = [
  {
    id: 'preset-password',
    label: 'Reset locked password & sign-in help (Auto-Resolve)',
    customer_email: 'maya.sharma@indiebuilder.app',
    channel: 'web_form',
    subject: 'Forgot password and cannot log in to my account',
    body: 'Hi team, I forgot my password for CloudPulse and now my account is locked after failed sign in attempts. How do I reset my password?',
  },
  {
    id: 'preset-outage',
    label: 'Enterprise 502 checkout outage escalation (P0 VIP)',
    customer_email: 'elena.vance@apexfintech.com',
    channel: 'email',
    subject: 'URGENT: Production checkout failing with 502 Bad Gateway',
    body: 'Our EU-West payment gateway integration is throwing 502 Bad Gateway and webhook timeout errors for 20 minutes! Production is down and we are losing sales immediately!',
  },
  {
    id: 'preset-billing-pii',
    label: 'Duplicate $2,400 charge with credit card PII (HITL)',
    customer_email: 'sofia.chen@northstarretail.com',
    channel: 'email',
    subject: 'Double charged $2,400 on invoice INV-88421 — refund needed',
    body: 'We were double charged $2,400 on card 4532-1190-8834-2219 for INV-88421! This is unacceptable. Please refund the duplicate charge right away or we will file a chargeback.',
  },
  {
    id: 'preset-security',
    label: 'Leaked API key & suspected unauthorized breach (SecOps)',
    customer_email: 'security@cobaltbank.com',
    channel: 'api',
    subject: 'Suspected unauthorized access and leaked API key',
    body: 'Our security team detected suspicious login activity from an unknown IP and a leaked token cp_live_99aBcDeF123456. Suspected breach — need SecOps incident response ASAP.',
  },
]
