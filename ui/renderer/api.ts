const BASE = (window as any).gt?.apiBase || 'http://127.0.0.1:8787';
const TOKEN = (window as any).gt?.apiToken || '';

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { 'content-type': 'application/json' };
  if (TOKEN) headers['X-GT-Token'] = TOKEN;
  const r = await fetch(BASE + path, { headers, ...init });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export function wsUrl(path: string): string {
  const u = new URL(BASE);
  u.protocol = u.protocol === 'https:' ? 'wss:' : 'ws:';
  u.pathname = path;
  if (TOKEN) u.searchParams.set('token', TOKEN);
  return u.toString();
}

export const api = {
  health: () => j<{ ok: boolean; version: string }>('/health'),
  statsToday: () => j<any>('/stats/today'),
  statsCohorts: () => j<any>('/stats/cohorts'),
  profilesList: () => j<any>('/profiles?limit=50'),
  profilesGenerate: (count: number) =>
    j<any>('/profiles/generate', { method: 'POST',
      body: JSON.stringify({ count }) }),
  profilesHousekeep: () => j<any>('/profiles/housekeep', { method: 'POST' }),
  campaigns: () => j<any>('/campaigns'),
  campaignCreate: (body: any) =>
    j<any>('/campaigns', { method: 'POST', body: JSON.stringify(body) }),
  campaignDelete: (cid: string) =>
    j<any>(`/campaigns/${cid}`, { method: 'DELETE' }),
  planDay: (campaign_id: string, sessions: number) =>
    j<any>('/scheduler/plan-day', { method: 'POST',
            body: JSON.stringify({ campaign_id, sessions }) }),
  schedStart: (concurrency: number) =>
    j<any>(`/scheduler/start?concurrency=${concurrency}&headless=true`,
            { method: 'POST' }),
  schedStop: () => j<any>('/scheduler/stop', { method: 'POST' }),
  schedStatus: () => j<any>('/scheduler/status'),
  guardSweep: () => j<any>('/guard/sweep', { method: 'POST' }),
  guardStatus: () => j<any>('/guard/status'),
  guardResume: (cid: string) =>
    j<any>(`/guard/resume/${cid}`, { method: 'POST' }),
  proxyCircuits: () => j<any>('/proxy/circuits'),
  alerts: () => j<any>('/alerts'),
  logsSnapshot: () => j<any>('/logs?limit=500'),
  traces: (campaignId?: string) =>
    j<any>('/traces' + (campaignId ? `?campaign_id=${campaignId}` : '')),
  traceArtifacts: (sessionId: string) =>
    j<any>(`/traces/${sessionId}/artifacts`),
};
