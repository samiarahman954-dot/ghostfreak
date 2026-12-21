import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

const TIP = {
  total: 'Total profiles in your vault — the pool of fake "people" available for sessions. Aim for total ≥ daily session count so each profile is reused only a couple of times per day.',
  nursery: 'Freshly generated profiles. They sit here 7 days (aging) before being promoted to active. Nursery profiles are NOT used for real traffic — they look too fresh and get flagged.',
  active: 'Mature profiles used for live sessions. Pool rotates: scheduler picks randomly, honors geo/device match against the campaign.',
  retired: 'Profiles that reached their session lifespan (6 months default) or were flagged. No longer used; kept for audit only.',
  count_input: 'How many new profiles to generate. 200 is a safe start. Takes a few seconds; each profile is a full browser fingerprint (UA, screen, fonts, canvas, timezone, geo, device).',
  generate: 'Create N new profiles. They land in nursery and need 7 days aging before going active. Can run again later to add more.',
  housekeep: 'Promote eligible nursery profiles to active (aged ≥ 7 days) and retire profiles that have hit their session limit. Run once per day.',
  label_col: 'Short human-readable identifier for the profile.',
  state_col: 'nursery (aging), active (used for traffic), or retired (end of life).',
  device_col: 'mobile or desktop. Decides which traffic sources are eligible (TikTok → mobile only; LinkedIn → desktop only).',
  os_col: 'Operating system — Windows/macOS/Android/iOS. Drives UA, fonts, codecs, screen DPI.',
  browser_col: 'Chrome, Firefox, Safari, or Edge. Drives version string, feature flags, JS fingerprint.',
  country_col: 'Geo country of the profile. Proxy router picks IPs ONLY from this country for this profile.',
  sessions_col: 'Lifetime session count. Profiles retire after ~400 sessions to avoid over-use flags.',
  health_col: '0.0-1.0 score. Drops when sessions fail or Adsterra flags IVT. Below 0.3 the profile is auto-retired.',
};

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
      <h1 className="text-2xl font-bold">
        Profiles
        <span className="text-xs text-slate-500 ml-3">hover anything for help</span>
      </h1>

      <div className="panel flex items-center gap-4">
        <div className="flex gap-6 text-sm">
          <span title={TIP.total}>total: <b>{total}</b></span>
          <span title={TIP.nursery}>nursery: <b className="text-amber-400">{counts.nursery ?? 0}</b></span>
          <span title={TIP.active}>active: <b className="text-emerald-400">{counts.active ?? 0}</b></span>
          <span title={TIP.retired}>retired: <b className="text-slate-500">{counts.retired ?? 0}</b></span>
        </div>
        <input type="number" min={1} max={5000}
          value={count} onChange={e => setCount(+e.target.value)}
          title={TIP.count_input}
          className="input w-32 ml-auto" />
        <button className="btn" onClick={doGenerate} disabled={busy} title={TIP.generate}>
          {busy ? 'Working…' : 'Generate'}
        </button>
        <button className="btn-ghost" onClick={doHousekeep} disabled={busy} title={TIP.housekeep}>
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
                  <th title={TIP.label_col}>label</th>
                  <th title={TIP.state_col}>state</th>
                  <th title={TIP.device_col}>device</th>
                  <th title={TIP.os_col}>os</th>
                  <th title={TIP.browser_col}>browser</th>
                  <th title={TIP.country_col}>country</th>
                  <th title={TIP.sessions_col}>sessions</th>
                  <th title={TIP.health_col}>health</th>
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
