import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

// Fields grouped for presentation — shape matches settings_routes._KNOWN_KEYS.
const GROUPS: { title: string; fields: { key: string; label: string;
    type?: 'text'|'password'; hint?: string }[] }[] = [
  { title: 'Residential proxy (choose one — PacketStream recommended)', fields: [
    { key: 'PACKETSTREAM_USERNAME', label: 'PacketStream username' },
    { key: 'PACKETSTREAM_PASSWORD', label: 'PacketStream password', type: 'password' },
    { key: 'IPROYAL_USERNAME', label: 'IPRoyal username' },
    { key: 'IPROYAL_PASSWORD', label: 'IPRoyal password', type: 'password' },
    { key: 'BRIGHTDATA_USERNAME', label: 'BrightData username' },
    { key: 'BRIGHTDATA_PASSWORD', label: 'BrightData password', type: 'password' },
  ]},
  { title: 'Adsterra', fields: [
    { key: 'ADSTERRA_API_KEY', label: 'Adsterra API key', type: 'password',
      hint: 'Profile → API tab → Generate token' },
    { key: 'GT_POSTBACK_SECRET', label: 'Postback HMAC secret', type: 'password',
      hint: 'Any random string — used to sign S2S postback URLs' },
  ]},
  { title: 'Alert webhooks (optional — any set, alerts fan out)', fields: [
    { key: 'SLACK_ALERT_WEBHOOK_URL', label: 'Slack webhook URL' },
    { key: 'DISCORD_ALERT_WEBHOOK_URL', label: 'Discord webhook URL' },
    { key: 'TELEGRAM_BOT_TOKEN', label: 'Telegram bot token', type: 'password' },
    { key: 'TELEGRAM_CHAT_ID', label: 'Telegram chat ID' },
    { key: 'ALERT_WEBHOOK_URL', label: 'Generic webhook URL' },
  ]},
  { title: 'Runtime flags', fields: [
    { key: 'GT_RAM_MODE', label: 'RAM mode (low / normal / high / auto)',
      hint: '8 GB machine → low. 16 GB+ → normal.' },
    { key: 'GT_RESOURCE_BLOCK_MODE', label: 'Resource block (off / balanced / aggressive)',
      hint: 'balanced strips images/fonts — saves 90% bandwidth.' },
    { key: 'GT_CURL_IMPERSONATE_FLAVOR', label: 'TLS impersonation flavor',
      hint: 'chrome, chrome116, ff117, safari15_5, edge101' },
    { key: 'GT_DIRECT_MODE', label: 'Direct WiFi mode — TESTING ONLY',
      hint: 'Set to 1 to run without proxy. Every session uses your real IP. Clear to go back to proxy mode.' },
  ]},
];

export function Settings() {
  const { push } = useToast();
  const [values, setValues] = useState<Record<string, string>>({});
  const [original, setOriginal] = useState<Record<string, string>>({});
  const [path, setPath] = useState('');
  const [exists, setExists] = useState(false);
  const [guard, setGuard] = useState<any>({ items: [] });
  const [circuits, setCircuits] = useState<any>({});
  const [alerts, setAlerts] = useState<any[]>([]);
  const [saving, setSaving] = useState(false);

  async function refresh() {
    const s = await runAction(push, 'Load settings',
                              () => api.getSettings(), { silent: true });
    if (s) {
      setValues(s.values);
      setOriginal(s.values);
      setPath(s.path);
      setExists(s.env_file_exists);
    }
    try { setGuard(await api.guardStatus()); } catch {}
    try { setCircuits(await api.proxyCircuits()); } catch {}
    try { setAlerts((await api.alerts()).items || []); } catch {}
  }

  useEffect(() => { refresh(); const t = setInterval(refresh, 10000);
                    return () => clearInterval(t); }, []);

  const dirty = useMemo(
    () => Object.keys(values).some(k => (values[k] || '') !== (original[k] || '')),
    [values, original]
  );

  async function save() {
    setSaving(true);
    try {
      // Only send changed keys.
      const payload: Record<string, string> = {};
      for (const k of Object.keys(values)) {
        if ((values[k] || '') !== (original[k] || '')) payload[k] = values[k] || '';
      }
      const r = await runAction(push, 'Save settings',
                                 () => api.saveSettings(payload));
      if (r) await refresh();
    } finally { setSaving(false); }
  }

  const haveAnyProxy = ['PACKETSTREAM','IPROYAL','BRIGHTDATA','OXYLABS','SMARTPROXY']
    .some(p => (values[p + '_USERNAME'] || '') && (values[p + '_PASSWORD'] || ''));
  const haveAdsterra = !!(values.ADSTERRA_API_KEY || '');
  const directMode = (values.GT_DIRECT_MODE || '') === '1';

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Settings &amp; Guard</h1>
          <div className="text-xs text-slate-500 mt-1">
            Config file: <code className="text-slate-300">{path || '(loading)'}</code>
            {exists ? <span className="ml-2 text-emerald-400">✓ file exists</span>
                    : <span className="ml-2 text-amber-400">not created yet — hit Save</span>}
          </div>
        </div>
        <div className="flex gap-2">
          <button className={'btn ' + (dirty ? '' : 'opacity-40 pointer-events-none')}
                  onClick={save} disabled={saving}>
            {saving ? 'Saving…' : (dirty ? 'Save changes' : 'No changes')}
          </button>
          <button className="btn-ghost"
                  onClick={() => runAction(push, 'Adsterra sweep',
                                            () => api.guardSweep())}>
            Sweep Adsterra now
          </button>
        </div>
      </div>

      {/* Readiness banner */}
      <div className="panel">
        <div className="text-sm text-slate-400 mb-2">Readiness</div>
        {directMode ? (
          <div className="bg-amber-950 border border-amber-700 rounded p-3 text-amber-200 text-sm">
            🧪 <b>Direct WiFi mode</b> — sessions use your own IP, no proxy.
            Testing only. To switch to production: fill proxy credentials
            below, then clear GT_DIRECT_MODE under Runtime flags, then Save.
          </div>
        ) : (
          <div className="flex gap-6 text-sm">
            <span className={haveAnyProxy ? 'text-emerald-400' : 'text-red-400'}>
              {haveAnyProxy ? '✓' : '✗'} Proxy credentials
            </span>
            <span className={haveAdsterra ? 'text-emerald-400' : 'text-red-400'}>
              {haveAdsterra ? '✓' : '✗'} Adsterra API key
            </span>
            <span className="text-slate-400">
              (both required before sessions can run)
            </span>
          </div>
        )}
      </div>

      {GROUPS.map(g => (
        <div key={g.title} className="panel space-y-3">
          <div className="font-semibold">{g.title}</div>
          <div className="grid grid-cols-2 gap-4">
            {g.fields.map(f => (
              <label key={f.key} className="flex flex-col gap-1">
                <span className="text-xs text-slate-400">{f.label}</span>
                <input className="input"
                       type={f.type === 'password' ? 'password' : 'text'}
                       value={values[f.key] ?? ''}
                       placeholder={values[f.key] === '***' ? '(saved — leave as ***)' : ''}
                       onChange={e => setValues(v => ({ ...v, [f.key]: e.target.value }))} />
                {f.hint && <span className="text-[11px] text-slate-500">{f.hint}</span>}
              </label>
            ))}
          </div>
        </div>
      ))}

      {/* Operational panels below the form */}
      <div className="panel">
        <div className="font-semibold mb-2">Guard state per campaign</div>
        {(guard.items || []).length === 0
          ? <div className="text-sm text-slate-500">No campaigns yet.</div>
          : (
            <table className="w-full text-sm">
              <thead><tr className="text-slate-400">
                <th className="text-left py-1">campaign</th>
                <th>paused</th><th>throttle</th><th>today sessions</th>
                <th>cooldown</th><th>alert</th>
              </tr></thead>
              <tbody>
                {guard.items.map((r: any) => (
                  <tr key={r.campaign_id}>
                    <td className="py-1">{r.campaign_id}</td>
                    <td className="text-center">{r.paused ? '🔴 paused' : '🟢'}</td>
                    <td className="text-center">{((r.throttle_factor ?? r.throttle ?? 1) * 100).toFixed(0)}%</td>
                    <td className="text-center">{r.today_sessions ?? '—'}</td>
                    <td className="text-center">{r.cooldown_until || '—'}</td>
                    <td className="text-center">{r.last_alert || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>

      <div className="panel">
        <div className="font-semibold mb-2">Proxy circuit breakers</div>
        {Object.keys(circuits || {}).length === 0
          ? <div className="text-sm text-slate-500">No circuits recorded yet.</div>
          : (
            <table className="w-full text-sm">
              <thead><tr className="text-slate-400">
                <th className="text-left py-1">provider:country</th>
                <th>state</th><th>fails</th><th>last probe</th>
              </tr></thead>
              <tbody>
                {Object.entries(circuits).map(([k, v]: any) => (
                  <tr key={k}>
                    <td className="py-1">{k}</td>
                    <td className="text-center">{v.state}</td>
                    <td className="text-center">{v.fail_count ?? 0}</td>
                    <td className="text-center">{v.last_probe || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>

      <div className="panel">
        <div className="font-semibold mb-2">Recent alerts</div>
        {alerts.length === 0
          ? <div className="text-sm text-slate-500">No alerts.</div>
          : (
            <table className="w-full text-sm">
              <thead><tr className="text-slate-400">
                <th className="text-left py-1">when</th>
                <th className="text-left">kind</th><th className="text-left">scope</th>
                <th className="text-left">message</th><th>delivered</th>
              </tr></thead>
              <tbody>
                {alerts.map(a => (
                  <tr key={a.id}>
                    <td className="py-1">{a.created_at?.slice(0, 19).replace('T', ' ')}</td>
                    <td>{a.kind}</td><td>{a.scope}</td>
                    <td className="text-slate-300">{a.message}</td>
                    <td className="text-center">{a.delivered ? '✓' : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
      </div>
    </div>
  );
}
