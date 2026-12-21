import React, { useEffect, useState } from 'react';
import { api } from '../api';

export function Profiles() {
  const [data, setData] = useState<any>({ items: [], counts: {} });
  const [count, setCount] = useState(100);

  async function refresh() { setData(await api.profilesList()); }
  useEffect(() => { refresh(); }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Profiles</h1>

      <div className="panel flex items-center gap-3">
        <div>State: <b>{JSON.stringify(data.counts)}</b></div>
        <input type="number" min={1} max={5000}
          value={count} onChange={e => setCount(+e.target.value)}
          className="input w-32 ml-auto" />
        <button className="btn"
          onClick={async () => { await api.profilesGenerate(count); refresh(); }}>
          Generate
        </button>
        <button className="btn-ghost"
          onClick={async () => { await api.profilesHousekeep(); refresh(); }}>
          Housekeep
        </button>
      </div>

      <div className="panel">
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
                <td>{p.device}</td>
                <td>{p.os}</td>
                <td>{p.browser}</td>
                <td>{p.country}/{p.city}</td>
                <td>{p.sessions}</td>
                <td>{p.health}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
