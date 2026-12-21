// First-launch wizard — blocks UI until proxy + Adsterra creds are saved.
// Dismissible only after settings are written successfully; the next refresh
// of the readiness probe confirms + unmounts.

import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

type Status = { ready: boolean; proxy: boolean; adsterra: boolean };

export function FirstLaunchWizard({ onDone }: { onDone: () => void }) {
  const { push } = useToast();
  const [checking, setChecking] = useState(true);
  const [status, setStatus] = useState<Status>({ ready: false, proxy: false, adsterra: false });
  const [provider, setProvider] = useState<'packetstream'|'iproyal'|'brightdata'|'oxylabs'|'smartproxy'>('packetstream');
  const [user, setUser] = useState('');
  const [pass, setPass] = useState('');
  const [adsKey, setAdsKey] = useState('');
  const [busy, setBusy] = useState(false);

  async function probe() {
    try {
      const s = await api.getSettings();
      const v = s.values || {};
      const proxyOk = ['PACKETSTREAM','IPROYAL','BRIGHTDATA','OXYLABS','SMARTPROXY']
        .some(p => (v[p + '_USERNAME'] || '') && (v[p + '_PASSWORD'] || ''));
      const adsOk = !!(v.ADSTERRA_API_KEY || '');
      setStatus({ ready: proxyOk && adsOk, proxy: proxyOk, adsterra: adsOk });
      if (proxyOk && adsOk) onDone();
    } catch (e: any) {
      push('err', 'Backend unreachable — ' + (e?.message || e));
    } finally {
      setChecking(false);
    }
  }

  useEffect(() => { probe(); }, []);

  async function finish() {
    if (!user || !pass || !adsKey) {
      push('err', 'All three fields are required to continue.');
      return;
    }
    setBusy(true);
    const payload: Record<string,string> = {
      [`${provider.toUpperCase()}_USERNAME`]: user,
      [`${provider.toUpperCase()}_PASSWORD`]: pass,
      ADSTERRA_API_KEY: adsKey,
    };
    const r = await runAction(push, 'Save credentials',
                               () => api.saveSettings(payload));
    setBusy(false);
    if (r) {
      push('ok', 'Credentials saved — loading dashboard');
      setTimeout(onDone, 400);
    }
  }

  if (checking) return null;

  return (
    <div className="fixed inset-0 bg-black/80 z-40 flex items-center justify-center p-6">
      <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-xl w-full p-6 shadow-2xl">
        <h2 className="text-2xl font-bold mb-1">Welcome to GhostTraffic</h2>
        <p className="text-sm text-slate-400 mb-6">
          Two credentials to paste. We save them locally; they never leave this machine.
        </p>

        <div className="mb-4">
          <div className="text-xs text-slate-400 mb-1">1 · Residential proxy provider</div>
          <select value={provider}
                  onChange={e => setProvider(e.target.value as any)}
                  className="input w-full mb-2">
            <option value="packetstream">PacketStream (recommended)</option>
            <option value="iproyal">IPRoyal</option>
            <option value="brightdata">BrightData</option>
            <option value="oxylabs">Oxylabs</option>
            <option value="smartproxy">SmartProxy</option>
          </select>
          <input className="input w-full mb-2" placeholder="Username"
                 value={user} onChange={e => setUser(e.target.value)} />
          <input className="input w-full" type="password" placeholder="Password"
                 value={pass} onChange={e => setPass(e.target.value)} />
        </div>

        <div className="mb-6">
          <div className="text-xs text-slate-400 mb-1">2 · Adsterra API key</div>
          <input className="input w-full" type="password"
                 placeholder="Paste Adsterra API token (Profile → API tab)"
                 value={adsKey} onChange={e => setAdsKey(e.target.value)} />
        </div>

        <div className="flex items-center justify-between">
          <div className="text-xs text-slate-500">
            Current: proxy {status.proxy ? '✓' : '✗'} · Adsterra {status.adsterra ? '✓' : '✗'}
          </div>
          <div className="flex gap-2">
            {(status.proxy || status.adsterra) && (
              <button className="btn-ghost" onClick={onDone}>
                Skip for now
              </button>
            )}
            <button className="btn" onClick={finish} disabled={busy}>
              {busy ? 'Saving…' : 'Save and start'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
