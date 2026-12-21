import React, { useEffect, useState } from 'react';
import { api } from '../api';

export function Dashboard() {
  const [stats, setStats] = useState<any>({ sessions: 0, impressions: 0,
    smartlink_clicks: 0, revenue_estimate: 0 });
  const [sched, setSched] = useState<any>({ running: false, queue: {} });
  const [concurrency, setConcurrency] = useState(3);

  async function refresh() {
    try {
      setStats(await api.statsToday());
      setSched(await api.schedStatus());
    } catch (_) {}
  }

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 5000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <div className="flex gap-2">
          {!sched.running ? (
            <button className="btn"
              onClick={async () => { await api.schedStart(concurrency); refresh(); }}>
              Start
            </button>
          ) : (
            <button className="btn-ghost"
              onClick={async () => { await api.schedStop(); refresh(); }}>
              Stop
            </button>
          )}
          <input type="number" min={1} max={20}
            value={concurrency}
            onChange={e => setConcurrency(+e.target.value)}
            className="input w-24" />
        </div>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <KPI label="Sessions (24h)" value={stats.sessions} />
        <KPI label="Impressions" value={stats.impressions} />
        <KPI label="Smartlink clicks" value={stats.smartlink_clicks} />
        <KPI label="Revenue est." value={'$' + (stats.revenue_estimate || 0).toFixed(2)} />
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-2">Queue</div>
        <div className="flex gap-6">
          <div>pending: <b>{sched.queue?.pending ?? 0}</b></div>
          <div>inflight: <b>{sched.queue?.inflight ?? 0}</b></div>
          <div>ok: <b className="text-accent">{sched.queue?.ok ?? 0}</b></div>
          <div>err: <b className="text-danger">{sched.queue?.err ?? 0}</b></div>
        </div>
      </div>
    </div>
  );
}

function KPI({ label, value }: { label: string; value: any }) {
  return (
    <div className="panel">
      <div className="text-slate-400 text-sm">{label}</div>
      <div className="text-3xl font-bold mt-1">{value}</div>
    </div>
  );
}
