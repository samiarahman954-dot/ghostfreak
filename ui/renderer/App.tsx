import React, { useEffect, useState } from 'react';
import { Dashboard } from './components/Dashboard';
import { Campaigns } from './components/Campaigns';
import { Profiles } from './components/Profiles';
import { Settings } from './components/Settings';
import { Logs } from './components/Logs';
import { Traces } from './components/Traces';
import { ToastHost } from './toast';
import { FirstLaunchWizard } from './components/Wizard';
import { api } from './api';

type Tab = 'dash' | 'camp' | 'prof' | 'traces' | 'logs' | 'set';

const LABEL: Record<Tab, string> = {
  dash: 'Dashboard', camp: 'Campaigns', prof: 'Profiles',
  traces: 'Traces', logs: 'Logs', set: 'Settings & Guard',
};

export function App() {
  const [tab, setTab] = useState<Tab>('dash');
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizardChecked, setWizardChecked] = useState(false);

  // One-shot readiness probe on mount — show wizard if not ready.
  useEffect(() => {
    (async () => {
      try {
        const s = await api.getSettings();
        const v = s.values || {};
        const proxy = ['PACKETSTREAM','IPROYAL','BRIGHTDATA','OXYLABS','SMARTPROXY']
          .some((p: string) => (v[p + '_USERNAME'] || '') && (v[p + '_PASSWORD'] || ''));
        const ads = !!(v.ADSTERRA_API_KEY || '');
        const direct = (v.GT_DIRECT_MODE || '') === '1';
        if (!direct && (!proxy || !ads)) setWizardOpen(true);
      } catch {
        // Backend down — don't force wizard; user will see Settings error toasts.
      } finally {
        setWizardChecked(true);
      }
    })();
  }, []);

  return (
    <ToastHost>
      <div className="min-h-screen flex">
        <aside className="w-56 border-r border-border p-4 space-y-1 bg-panel">
          <div className="text-2xl font-bold mb-6 text-accent">GhostTraffic</div>
          {(Object.keys(LABEL) as Tab[]).map(t => (
            <div key={t}
                 onClick={() => setTab(t)}
                 className={'tab ' + (tab === t ? 'tab-active' : '')}>
              {LABEL[t]}
            </div>
          ))}
          <div className="text-xs text-slate-500 mt-6">v0.10.3</div>
        </aside>
        <main className="flex-1 p-6 overflow-y-auto">
          {tab === 'dash' && <Dashboard />}
          {tab === 'camp' && <Campaigns />}
          {tab === 'prof' && <Profiles />}
          {tab === 'traces' && <Traces />}
          {tab === 'logs' && <Logs />}
          {tab === 'set' && <Settings />}
        </main>
      </div>
      {wizardChecked && wizardOpen && (
        <FirstLaunchWizard onDone={() => { setWizardOpen(false); setTab('set'); }} />
      )}
    </ToastHost>
  );
}
