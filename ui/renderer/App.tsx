import React, { useState } from 'react';
import { Dashboard } from './components/Dashboard';
import { Campaigns } from './components/Campaigns';
import { Profiles } from './components/Profiles';
import { Settings } from './components/Settings';
import { Logs } from './components/Logs';
import { Traces } from './components/Traces';

type Tab = 'dash' | 'camp' | 'prof' | 'traces' | 'logs' | 'set';

const LABEL: Record<Tab, string> = {
  dash: 'Dashboard', camp: 'Campaigns', prof: 'Profiles',
  traces: 'Traces', logs: 'Logs', set: 'Settings & Guard',
};

export function App() {
  const [tab, setTab] = useState<Tab>('dash');

  return (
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
        <div className="text-xs text-slate-500 mt-6">v0.8.0</div>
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
  );
}
