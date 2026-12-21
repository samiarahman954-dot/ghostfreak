import React, { useEffect, useState } from 'react';
import { api } from '../api';

export function Settings() {
  const [guard, setGuard] = useState<any>({ items: [] });
  const [circuits, setCircuits] = useState<Record<string, any>>({});
  const [alerts, setAlerts] = useState<any[]>([]);

  async function refresh() {
    try { setGuard(await api.guardStatus()); } catch (_) {}
    try { setCircuits(await api.proxyCircuits()); } catch (_) {}
    try { setAlerts((await api.alerts()).items || []); } catch (_) {}
  }
  useEffect(() => { refresh(); }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings &amp; Guard</h1>

      <div className="panel">
        <div className="flex items-center justify-between mb-3">
          <div className="text-slate-400 text-sm">
            Credentials live in the .env file next to the app, or in
            system environment variables. Restart to apply changes.
          </div>
          <button className="btn"
            onClick={async () => { await api.guardSweep(); refresh(); }}>
            Sweep Adsterra now
          </button>
        </div>
        <ul className="text-sm text-slate-400 list-disc ml-5 space-y-1">
          <li>PACKETSTREAM, IPROYAL, BRIGHTDATA, OXYLABS, SMARTPROXY credentials</li>
          <li>ADSTERRA_API_KEY</li>
          <li>SLACK/DISCORD/TELEGRAM/ALERT_WEBHOOK_URL (any set → alerts fan out)</li>
          <li>GT_API_TOKEN (API bearer token; auto-generated on first run)</li>
          <li>GT_SECRET_KEY (campaign-store encryption key)</li>
        </ul>
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-3">Guard state per campaign</div>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400">
              <th>campaign</th><th>paused</th><th>throttle</th>
              <th>today sessions</th><th>cooldown</th>
              <th>alert</th><th></th>
            </tr>
          </thead>
          <tbody>
            {guard.items.map((r: any) => (
              <tr key={r.campaign_id} className="border-t border-border">
                <td className="py-2">{r.campaign_id}</td>
                <td className={r.paused ? 'text-danger' : 'text-accent'}>
                  {r.paused ? 'yes' : 'no'}
                </td>
                <td>{Number(r.throttle ?? 1).toFixed(2)}</td>
                <td>{r.today_sessions}</td>
                <td>{r.cooldown_until
                      ? new Date(r.cooldown_until).toLocaleTimeString()
                      : '-'}</td>
                <td className="text-xs text-slate-400">{r.last_alert || '-'}</td>
                <td className="text-right">
                  {(r.paused || r.cooldown_until) && (
                    <button className="btn-ghost"
                      onClick={async () => {
                        await api.guardResume(r.campaign_id);
                        refresh();
                      }}>Resume</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-3">Proxy circuit breakers</div>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-400">
              <th>provider:country</th><th>ok</th><th>err</th>
              <th>open</th><th>cooldown (s)</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(circuits).map(([k, v]: any) => (
              <tr key={k} className="border-t border-border">
                <td className="py-2">{k}</td>
                <td>{v.ok}</td>
                <td>{v.err}</td>
                <td className={v.open ? 'text-danger' : 'text-accent'}>
                  {v.open ? 'open' : 'closed'}
                </td>
                <td>{v.cooldown_s}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-3">Recent alerts</div>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-400">
              <th>when</th><th>kind</th><th>scope</th>
              <th>message</th><th>delivered</th>
            </tr>
          </thead>
          <tbody>
            {alerts.map(a => (
              <tr key={a.id} className="border-t border-border">
                <td className="py-1">
                  {new Date(a.created_at).toLocaleTimeString()}
                </td>
                <td>{a.kind}</td>
                <td>{a.scope}</td>
                <td className="text-slate-300">{a.message}</td>
                <td className={a.delivered ? 'text-accent' : 'text-warn'}>
                  {a.delivered ? 'yes' : (a.error || 'pending')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
