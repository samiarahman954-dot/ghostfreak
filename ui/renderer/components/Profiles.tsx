import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

export function Profiles() {
  const { push } = useToast();
  const [data, setData] = useState<any>({ items: [], counts: {} });
  const [count, setCount] = useState(100);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const r = await runAction(push, 'Load profiles',
                               () => api.profilesList(), { silent: true });
    if (r) setData(r);
  }
  useEffect(() => { refresh(); }, []);

  async function doGenerate() {
    setBusy(true);
    try {
      const r = await runAction(push, `Generate ${count} profiles`,
                                 () => api.profilesGenerate(count));
      if (r) { push('ok', `Generated ${r.created ?? count} profiles`); refresh(); }
    } finally { setBusy(false); }
  }

  async function doHousekeep() {
    setBusy(true);
    try {
      const r = await runAction(push, 'Run housekeep', () => api.profilesHousekeep());
      if (r) refresh();
    } finally { setBusy(false); }
  }

  const counts = data.counts || {};
  const total = (counts.nursery||0) + (counts.active||0) + (counts.retired||0);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Profiles</h1>

      <div className="panel flex items-center gap-4">
        <div className="flex gap-6 text-sm">
          <span>total: <b>{total}</b></span>
          <span>nursery: <b className="text-amber-400">{counts.nursery ?? 0}</b></span>
          <span>active: <b className="text-emerald-400">{counts.active ?? 0}</b></span>
          <span>retired: <b className="text-slate-500">{counts.retired ?? 0}</b></span>
        </div>
        <input type="number" min={1} max={5000}
          value={count} onChange={e => setCount(+e.target.value)}
          className="input w-32 ml-auto" />
        <button className="btn" onClick={doGenerate} disabled={busy}>
          {busy ? 'Working…' : 'Generate'}
        </button>
        <button className="btn-ghost" onClick={doHousekeep} disabled={busy}>
          Housekeep
        </button>
      </div>

      <div className="panel">
        {(data.items || []).length === 0
          ? <div className="text-slate-500 text-sm">
              No profiles yet. Set a count and hit Generate.
            </div>
          : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-400">
                  <th>label</th><th>state</th><th>device</th>
                  <th>os</th><th>browser</th><th>country</th>
                  <th>sessions</th><th>health</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((p: any) => (
                  <tr key={p.id} className="border-t border-border">
                    <td className="py-2">{p.label}</td>
                    <td>{p.state}</td>
                    <td>{p.device || p.device_type}</td>
                    <td>{p.os}</td>
                    <td>{p.browser}</td>
                    <td>{p.country || p.geo_country}{p.city ? '/' + p.city : ''}</td>
                    <td>{p.sessions ?? p.session_count}</td>
                    <td>{(p.health ?? 1).toFixed ? p.health.toFixed(2) : p.health}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </div>
  );
}
