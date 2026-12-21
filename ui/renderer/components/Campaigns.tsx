import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

export function Campaigns() {
  const { push } = useToast();
  const [items, setItems] = useState<any[]>([]);
  const [form, setForm] = useState<any>({
    id: '', name: '', target_url: '',
    target_urls_extra: '',
    smartlink_selector: '', smartlink_url: '',
    target_keywords: '', target_dwell_seconds_min: 90,
    target_dwell_seconds_max: 300, smartlink_click_probability: 0.6,
    adsterra_placement_ids: '',
    daily_session_cap: '',
    daily_revenue_cap: '',
    view_only_mode: false,
    referrer_chain_depth: 0,
    tab_switch_probability: 0.15,
    revisit_schedule_days: '',
  });
  const [sessions, setSessions] = useState<Record<string, number>>({});

  async function refresh() {
    const r = await runAction(push, 'Load campaigns',
                               () => api.campaigns(), { silent: true });
    if (r) setItems(r.items);
  }
  useEffect(() => { refresh(); }, []);

  function splitList(s: string): string[] {
    return (s || '').split(',').map(x => x.trim()).filter(Boolean);
  }
  function intList(s: string): number[] {
    return splitList(s).map(n => +n).filter(n => !Number.isNaN(n));
  }

  async function save() {
    if (!form.id || !form.target_url) {
      push('err', 'ID and Target URL are required');
      return;
    }
    const r = await runAction(push, `Save campaign "${form.id}"`, () =>
      api.campaignCreate({
        id: form.id, name: form.name || form.id, target_url: form.target_url,
        target_urls_extra: splitList(form.target_urls_extra),
        smartlink_selector: form.smartlink_selector || null,
        smartlink_url: form.smartlink_url || null,
        target_keywords: splitList(form.target_keywords),
        adsterra_placement_ids: splitList(form.adsterra_placement_ids),
        target_dwell_seconds_min: +form.target_dwell_seconds_min,
        target_dwell_seconds_max: +form.target_dwell_seconds_max,
        smartlink_click_probability: +form.smartlink_click_probability,
        daily_session_cap: form.daily_session_cap ? +form.daily_session_cap : null,
        daily_revenue_cap: form.daily_revenue_cap ? +form.daily_revenue_cap : null,
        view_only_mode: !!form.view_only_mode,
        referrer_chain_depth: +form.referrer_chain_depth,
        tab_switch_probability: +form.tab_switch_probability,
        revisit_schedule_days: intList(form.revisit_schedule_days),
      })
    );
    if (r) refresh();
  }

  async function plan(id: string) {
    const n = sessions[id] || 200;
    const r = await runAction(push, `Plan day: ${id} × ${n}`,
                               () => api.planDay(id, n));
    if (r) push('ok', `Enqueued ${r.enqueued ?? n} jobs for ${id}`);
  }

  async function copyPostback(cid: string) {
    const r = await runAction(push, 'Build postback URL',
                               () => api.postbackUrl(cid), { silent: true });
    if (r?.url) {
      try {
        await navigator.clipboard.writeText(r.url);
        push('ok', 'Postback URL copied — paste into Adsterra offer settings');
      } catch {
        // Clipboard can fail in locked-down environments; fall back to toast.
        push('info', r.url);
      }
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Campaigns</h1>

      <div className="panel space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Field label="ID (slug)" value={form.id}
            onChange={v => setForm({ ...form, id: v })} />
          <Field label="Name" value={form.name}
            onChange={v => setForm({ ...form, name: v })} />
          <Field label="Target URL" value={form.target_url}
            onChange={v => setForm({ ...form, target_url: v })} />
          <Field label="Extra target URLs (comma-sep, rotates)"
            value={form.target_urls_extra}
            onChange={v => setForm({ ...form, target_urls_extra: v })} />
          <Field label="Smartlink CSS selector"
            value={form.smartlink_selector}
            onChange={v => setForm({ ...form, smartlink_selector: v })} />
          <Field label="Smartlink URL (optional)"
            value={form.smartlink_url}
            onChange={v => setForm({ ...form, smartlink_url: v })} />
          <Field label="Keywords (comma-sep)"
            value={form.target_keywords}
            onChange={v => setForm({ ...form, target_keywords: v })} />
          <Field label="Adsterra placement IDs (comma-sep)"
            value={form.adsterra_placement_ids}
            onChange={v => setForm({ ...form, adsterra_placement_ids: v })} />
          <Field label="Smartlink click prob (0..1)"
            value={form.smartlink_click_probability}
            onChange={v => setForm({ ...form, smartlink_click_probability: v })} />
          <Field label="Dwell min seconds"
            value={form.target_dwell_seconds_min}
            onChange={v => setForm({ ...form, target_dwell_seconds_min: v })} />
          <Field label="Dwell max seconds"
            value={form.target_dwell_seconds_max}
            onChange={v => setForm({ ...form, target_dwell_seconds_max: v })} />
          <Field label="Daily session cap (blank = none)"
            value={form.daily_session_cap}
            onChange={v => setForm({ ...form, daily_session_cap: v })} />
          <Field label="Daily revenue cap $"
            value={form.daily_revenue_cap}
            onChange={v => setForm({ ...form, daily_revenue_cap: v })} />
          <Field label="Referrer chain depth (0–3)"
            value={form.referrer_chain_depth}
            onChange={v => setForm({ ...form, referrer_chain_depth: v })} />
          <Field label="Tab-switch probability (0..1)"
            value={form.tab_switch_probability}
            onChange={v => setForm({ ...form, tab_switch_probability: v })} />
          <Field label="Revisit schedule (days, comma-sep e.g. 3,7)"
            value={form.revisit_schedule_days}
            onChange={v => setForm({ ...form, revisit_schedule_days: v })} />
          <label className="block">
            <div className="text-slate-400 text-xs mb-1">View-only mode</div>
            <input type="checkbox" checked={!!form.view_only_mode}
              onChange={e => setForm({ ...form, view_only_mode: e.target.checked })} />
            <span className="text-xs text-slate-400 ml-2">
              never click smartlinks or hover interactive elements
            </span>
          </label>
        </div>
        <button className="btn" onClick={save}>Save campaign</button>
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-3">Saved campaigns</div>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400">
              <th>id</th><th>name</th><th>target</th><th>placements</th>
              <th>view-only</th><th>cap</th>
              <th>daily sessions</th><th></th>
            </tr>
          </thead>
          <tbody>
            {items.map(c => (
              <tr key={c.id} className="border-t border-border">
                <td className="py-2">{c.id}</td>
                <td>{c.name}</td>
                <td>{c.target_hostname}</td>
                <td>{(c.adsterra_placement_ids || []).length}</td>
                <td>{c.view_only_mode ? 'yes' : 'no'}</td>
                <td>{c.daily_session_cap || '-'}</td>
                <td>
                  <input className="input w-24"
                    type="number" min={10} max={20000}
                    value={sessions[c.id] || 200}
                    onChange={e => setSessions({ ...sessions,
                      [c.id]: +e.target.value })} />
                </td>
                <td className="text-right space-x-2">
                  <button className="btn-ghost" onClick={() => plan(c.id)}>
                    Plan day
                  </button>
                  <button className="btn-ghost" onClick={() => copyPostback(c.id)}>
                    Copy postback
                  </button>
                  <button className="btn-ghost"
                    onClick={async () => {
                      const ok = await runAction(push, `Delete ${c.id}`,
                        () => api.campaignDelete(c.id));
                      if (ok) refresh();
                    }}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Field({ label, value, onChange }:
  { label: string; value: any; onChange: (v: any) => void }) {
  return (
    <label className="block">
      <div className="text-slate-400 text-xs mb-1">{label}</div>
      <input className="input" value={value}
        onChange={e => onChange(e.target.value)} />
    </label>
  );
}
