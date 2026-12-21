import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

export function Traces() {
  const { push } = useToast();
  const [items, setItems] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [artifacts, setArtifacts] = useState<string[]>([]);
  const [cohorts, setCohorts] = useState<any[]>([]);
  const [filter, setFilter] = useState('');

  async function refresh() {
    const r = await runAction(push, 'Load traces',
                               () => api.traces(), { silent: true });
    if (r) setItems(r.items || []);
    const c = await runAction(push, 'Load cohorts',
                               () => api.statsCohorts(), { silent: true });
    if (c) setCohorts(c.items || []);
  }

  useEffect(() => { refresh(); }, []);

  async function openTrace(row: any) {
    setSelected(row);
    try {
      const a = await api.traceArtifacts(row.id);
      setArtifacts(a.files || []);
    } catch (_) { setArtifacts([]); }
  }

  const filtered = filter
    ? items.filter(r => (r.campaign + r.entry + (r.keyword || '')
                          + r.outcome).toLowerCase().includes(filter.toLowerCase()))
    : items;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold">Session traces</h1>
        <input className="input max-w-md" placeholder="filter..."
          value={filter} onChange={e => setFilter(e.target.value)} />
        <button className="btn-ghost ml-auto" onClick={refresh}>Refresh</button>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="panel overflow-y-auto h-[55vh]">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-400">
                <th>when</th><th>campaign</th><th>outcome</th>
                <th>entry</th><th>imps</th><th>clicks</th><th>dwell</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(r => (
                <tr key={r.id}
                    onClick={() => openTrace(r)}
                    className={'cursor-pointer border-t border-border '
                      + (selected?.id === r.id ? 'bg-bg' : '')}>
                  <td className="py-1">
                    {r.started
                      ? new Date(r.started).toLocaleTimeString()
                      : '-'}
                  </td>
                  <td>{r.campaign}</td>
                  <td className={r.outcome === 'success'
                    ? 'text-accent' : 'text-danger'}>{r.outcome}</td>
                  <td>{r.entry || '-'}</td>
                  <td>{r.impressions}</td>
                  <td>{r.smartlink_clicks}</td>
                  <td>{r.dwell}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel overflow-y-auto h-[55vh]">
          {!selected && <div className="text-slate-500">
            Pick a session to inspect its step timeline and artifacts.
          </div>}
          {selected && (
            <div className="space-y-3 text-sm">
              <div>
                <div className="text-slate-400 text-xs">session</div>
                <div className="font-mono text-xs break-all">{selected.id}</div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div><span className="text-slate-400">campaign:</span> {selected.campaign}</div>
                <div><span className="text-slate-400">entry:</span> {selected.entry || '-'}</div>
                <div><span className="text-slate-400">keyword:</span> {selected.keyword || '-'}</div>
                <div><span className="text-slate-400">dwell:</span> {selected.dwell}s</div>
              </div>
              {selected.error && (
                <div className="text-danger text-xs break-all">
                  error: {selected.error}
                </div>
              )}

              <div className="mt-2 text-slate-400 text-xs">step timeline</div>
              <div className="font-mono text-xs space-y-0.5">
                {(selected.steps || []).map((s: any, i: number) => (
                  <div key={i} className="flex gap-2">
                    <span className="text-slate-500 w-12 shrink-0">
                      {s.t}s
                    </span>
                    <span className={s.status === 'fail'
                      ? 'text-danger' : 'text-slate-300'}>
                      {s.label}
                    </span>
                    <span className="text-slate-500">
                      {s.detail && Object.keys(s.detail).length
                        ? JSON.stringify(s.detail)
                        : ''}
                    </span>
                  </div>
                ))}
              </div>

              {artifacts.length > 0 && (
                <>
                  <div className="mt-2 text-slate-400 text-xs">artifacts</div>
                  <div className="text-xs space-y-0.5">
                    {artifacts.map(a => (
                      <div key={a} className="text-slate-300">{a}</div>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-2">
          Cohort analytics — session outcomes by (entry, country, chronotype)
        </div>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-400">
              <th>entry</th><th>country</th><th>chronotype</th>
              <th>sessions</th><th>impressions</th>
              <th>smartlink clicks</th><th>ctr</th>
            </tr>
          </thead>
          <tbody>
            {cohorts.map((r, i) => (
              <tr key={i} className="border-t border-border">
                <td className="py-1">{r.entry || '-'}</td>
                <td>{r.country}</td>
                <td>{r.chronotype}</td>
                <td>{r.sessions}</td>
                <td>{r.impressions}</td>
                <td>{r.smartlink_clicks}</td>
                <td>{(r.ctr * 100).toFixed(2)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
