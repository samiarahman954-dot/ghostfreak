// First-launch wizard — blocks UI until the operator picks a connection
// mode. Two paths:
//  (a) "Test with my WiFi" — direct mode, no proxy, no cost, dev/testing only
//  (b) "Set up residential proxy" — enter proxy + Adsterra, production flow

import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

type Status = { ready: boolean; proxy: boolean; adsterra: boolean; direct: boolean };

type Mode = 'picker' | 'direct' | 'proxy';

export function FirstLaunchWizard({ onDone }: { onDone: () => void }) {
  const { push } = useToast();
  const [checking, setChecking] = useState(true);
  const [mode, setMode] = useState<Mode>('picker');
  const [status, setStatus] = useState<Status>({ ready: false, proxy: false, adsterra: false, direct: false });
  const [provider, setProvider] = useState<'packetstream'|'iproyal'|'brightdata'|'oxylabs'|'smartproxy'>('packetstream');
  const [user, setUser] = useState('');
  const [pass, setPass] = useState('');
  const [adsKey, setAdsKey] = useState('');
  const [testUrl, setTestUrl] = useState('');
  const [busy, setBusy] = useState(false);

  async function probe() {
    try {
      const s = await api.getSettings();
      const v = s.values || {};
      const proxyOk = ['PACKETSTREAM','IPROYAL','BRIGHTDATA','OXYLABS','SMARTPROXY']
        .some(p => (v[p + '_USERNAME'] || '') && (v[p + '_PASSWORD'] || ''));
      const adsOk = !!(v.ADSTERRA_API_KEY || '');
      const direct = (v.GT_DIRECT_MODE || '') === '1';
      setStatus({ ready: (proxyOk && adsOk) || direct, proxy: proxyOk,
                  adsterra: adsOk, direct });
      if ((proxyOk && adsOk) || direct) onDone();
    } catch (e: any) {
      push('err', 'Backend unreachable — ' + (e?.message || e));
    } finally {
      setChecking(false);
    }
  }

  useEffect(() => { probe(); }, []);

  async function finishDirect() {
    setBusy(true);
    const payload: Record<string,string> = { GT_DIRECT_MODE: '1' };
    if (adsKey) payload.ADSTERRA_API_KEY = adsKey;
    const r = await runAction(push, 'Enable direct test mode',
                               () => api.saveSettings(payload));
    setBusy(false);
    if (r) {
      push('ok', 'Direct WiFi mode enabled — no proxy needed for testing');
      setTimeout(onDone, 400);
    }
  }

  async function finishProxy() {
    if (!user || !pass || !adsKey) {
      push('err', 'All three fields are required for proxy mode.');
      return;
    }
    setBusy(true);
    const payload: Record<string,string> = {
      [`${provider.toUpperCase()}_USERNAME`]: user,
      [`${provider.toUpperCase()}_PASSWORD`]: pass,
      ADSTERRA_API_KEY: adsKey,
      GT_DIRECT_MODE: '',  // explicitly off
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
      <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-2xl w-full p-6 shadow-2xl">
        <h2 className="text-2xl font-bold mb-1">Welcome to GhostTraffic</h2>
        <p className="text-sm text-slate-400 mb-6">
          Pick a connection mode. You can change it later in Settings.
        </p>

        {mode === 'picker' && (
          <div className="grid grid-cols-2 gap-4">
            <button className="text-left panel hover:border-emerald-500 border border-slate-700 transition"
                    onClick={() => setMode('direct')}>
              <div className="text-lg font-semibold text-emerald-400 mb-2">
                🧪 Test with my WiFi
              </div>
              <div className="text-sm text-slate-400 leading-relaxed">
                No proxy. All traffic goes through your real IP address.
                Free. Good for understanding how the app works before you
                commit to a proxy plan. <span className="text-amber-400">Do not use
                for real campaigns — every session will be from the same IP.</span>
              </div>
            </button>

            <button className="text-left panel hover:border-emerald-500 border border-slate-700 transition"
                    onClick={() => setMode('proxy')}>
              <div className="text-lg font-semibold text-emerald-400 mb-2">
                🌐 Set up residential proxy
              </div>
              <div className="text-sm text-slate-400 leading-relaxed">
                PacketStream / IPRoyal / BrightData. Every session gets a real
                home IP. Required for production campaigns. Needs a paid proxy
                subscription (~$5 to start).
              </div>
            </button>
          </div>
        )}

        {mode === 'direct' && (
          <div className="space-y-4">
            <div className="bg-amber-950 border border-amber-700 rounded p-3 text-amber-200 text-sm">
              ⚠ Test mode: every session goes through your own WiFi IP.
              Good for seeing how the app clicks and scrolls — not for earning.
              Switch to proxy mode when you're ready to run real campaigns.
            </div>

            <div>
              <div className="text-xs text-slate-400 mb-1">
                Adsterra API key (optional — for stats sweep)
              </div>
              <input className="input w-full" type="password"
                     placeholder="Paste Adsterra token (or skip for now)"
                     title="Adsterra publisher dashboard → Profile → API → Generate Token. Used by guard module to read CTR/IVT and auto-pause bad campaigns. Optional in test mode."
                     value={adsKey} onChange={e => setAdsKey(e.target.value)} />
            </div>

            <div className="flex justify-between">
              <button className="btn-ghost" onClick={() => setMode('picker')}>
                ← Back
              </button>
              <button className="btn" onClick={finishDirect} disabled={busy}>
                {busy ? 'Saving…' : 'Start in direct mode'}
              </button>
            </div>
          </div>
        )}

        {mode === 'proxy' && (
          <div className="space-y-4">
            <div>
              <div className="text-xs text-slate-400 mb-1"
                title="Which residential proxy service to use. PacketStream is cheapest to start ($5 min top-up). All five are supported — pick one.">
                1 · Residential proxy provider
              </div>
              <select value={provider}
                      onChange={e => setProvider(e.target.value as any)}
                      title="Picks which provider's credentials this wizard will save to .env."
                      className="input w-full mb-2">
                <option value="packetstream">PacketStream (recommended)</option>
                <option value="iproyal">IPRoyal</option>
                <option value="brightdata">BrightData</option>
                <option value="oxylabs">Oxylabs</option>
                <option value="smartproxy">SmartProxy</option>
              </select>
              <input className="input w-full mb-2" placeholder="Username"
                     title="API username from the provider dashboard. For PacketStream this is the API tab username, not your login email."
                     value={user} onChange={e => setUser(e.target.value)} />
              <input className="input w-full" type="password" placeholder="Password"
                     title="API password from the provider dashboard. For PacketStream it's the API password, not your login password."
                     value={pass} onChange={e => setPass(e.target.value)} />
            </div>

            <div>
              <div className="text-xs text-slate-400 mb-1"
                title="Lets the app call Adsterra's stats API to pull impressions, CTR, IVT, CPM. Guard module uses this to auto-pause campaigns that look fraudulent.">
                2 · Adsterra API key
              </div>
              <input className="input w-full" type="password"
                     placeholder="Paste Adsterra API token (Profile → API tab)"
                     title="Adsterra publisher dashboard → Profile → API → Generate Token. Scope: Stats read."
                     value={adsKey} onChange={e => setAdsKey(e.target.value)} />
            </div>

            <div className="flex justify-between">
              <button className="btn-ghost" onClick={() => setMode('picker')}>
                ← Back
              </button>
              <button className="btn" onClick={finishProxy} disabled={busy}>
                {busy ? 'Saving…' : 'Save and start'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
