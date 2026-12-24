import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

const TIP = {
  start: 'Start the scheduler. Workers pick pending jobs from the queue and run real browser sessions. Set concurrency on the right first (3-5 on 8GB RAM, up to 10 on 16GB).',
  stop: 'Stop the scheduler. In-flight sessions finish cleanly; pending jobs stay queued for the next Start.',
  concurrency: 'How many browser sessions run in parallel. 8GB RAM = 3-5. 16GB = up to 10. Higher = faster traffic but more RAM pressure; too high = Chromium crashes.',
  headless: 'Show Chromium windows while sessions run. CHECK = hidden (RAM-friendly, production). UNCHECK = every session opens a visible browser (demo / debugging).',
  sessions: 'Sessions finished in the last 24 hours across every campaign.',
  impressions: 'Ad impressions counted (each session lands on 1-3 ad slots).',
  smartlink_clicks: 'Number of smartlink clicks counted. Zero when every campaign is view-only mode.',
  revenue: 'Rough Adsterra earnings estimate. Live postback data from Adsterra replaces this once the postback URL is pasted into the offer.',
  queue_pending: 'Jobs enqueued (via Plan day) and waiting to be processed.',
  queue_inflight: 'Jobs currently being processed by a worker.',
  queue_ok: 'Jobs that completed cleanly.',
  queue_err: 'Jobs that failed. Check Logs tab for the reason.',
};

export function Dashboard() {
  const { push } = useToast();
  const [stats, setStats] = useState<any>({ sessions: 0, impressions: 0,
    smartlink_clicks: 0, revenue_estimate: 0 });
  const [sched, setSched] = useState<any>({ running: false, queue: {} });
  const [concurrency, setConcurrency] = useState(3);
  const [headless, setHeadless] = useState(true);
  const [readiness, setReadiness] = useState<any>(null);
  // Busy flag: disables Start/Stop and swaps label for visible feedback
  // during the 1-5s preflight+init / shutdown windows. Perception fix —
  // the underlying timing is intentional (preflight protects, shutdown
  // drains Chromium cleanly), but chef shouldn't see a 'dead' button.
  const [schedBusy, setSchedBusy] = useState<'starting' | 'stopping' | null>(null);

  async function refresh() {
    const s = await runAction(push, 'Load stats',
                               () => api.statsToday(), { silent: true });
    const q = await runAction(push, 'Load scheduler status',
                               () => api.schedStatus(), { silent: true });
    if (s) setStats(s);
    if (q) setSched(q);
    try {
      const r = await api.readiness();
      setReadiness(r);
    } catch {}
  }

  useEffect(() => {
    refresh();
    (async () => {
      try {
        const sm = await api.getSettings();
        setHeadless((sm.values?.GT_HEADLESS || '1') !== '0');
      } catch {}
    })();
    const t = setInterval(refresh, 5000);
    return () => clearInterval(t);
  }, []);

  async function toggleHeadless(next: boolean) {
    setHeadless(next);
    await runAction(push, next ? 'Hide browser windows' : 'Show browser windows',
      () => api.saveSettings({ GT_HEADLESS: next ? '1' : '0' }));
  }

  return (
    <div className="space-y-6">
      {readiness && readiness.issues?.length > 0 && (
        <div className="space-y-2">
          {readiness.issues.map((it: any) => (
            <div key={it.key}
                 className={`panel border-l-4 ${
                   it.level === 'error'
                     ? 'border-red-500 bg-red-950/40'
                     : 'border-amber-500 bg-amber-950/30'
                 }`}>
              <div className="flex items-start gap-2">
                <span className="text-lg leading-6">
                  {it.level === 'error' ? '🛑' : '⚠️'}
                </span>
                <div>
                  <div className="font-semibold">{it.message}</div>
                  <div className="text-sm text-slate-400 mt-1">
                    {it.fix}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">
          Dashboard
          <span className="text-xs text-slate-500 ml-3">hover any control for help</span>
        </h1>
        <div className="flex gap-2 items-center">
          <button className="btn-ghost"
            title="One-click setup: writes recommended Settings, generates the profile pool, creates a Starter campaign. Idempotent — safe to click more than once."
            onClick={async () => {
              const r = await runAction(push, 'Apply recommended preset',
                                         () => api.presetApply());
              if (r) {
                const p = r as any;
                push(`Preset: settings=${p.settings_written} profiles=+${p.profiles_generated} starter=${p.campaign_created}`);
                if (Array.isArray(p.missing_creds) && p.missing_creds.length) {
                  push(`Still need: ${p.missing_creds.join(', ')}`);
                }
                refresh();
              }
            }}>
            Apply Preset
          </button>
          {!sched.running ? (
            <button className="btn" title={TIP.start} disabled={!!schedBusy}
              onClick={async () => {
                setSchedBusy('starting');
                try {
                  const pf = await runAction(push, 'Preflight',
                                              () => api.schedPreflight(),
                                              { silent: true });
                  if (pf && Array.isArray(pf.blockers) && pf.blockers.length) {
                    for (const b of pf.blockers) push('err', b);
                    return;
                  }
                  if (pf && Array.isArray(pf.warnings)) {
                    for (const w of pf.warnings) push('info', w);
                  }
                  push('info', headless
                    ? 'Starting scheduler — first Chromium window opens '
                      + 'hidden within 5-10s. Watch the Queue counters.'
                    : 'Starting scheduler — first Chromium window should '
                      + 'open on screen within 5-10s.');
                  const r = await runAction(push,
                      `Start scheduler (concurrency=${concurrency})`,
                      () => api.schedStart(concurrency, headless));
                  if (r) refresh();
                } finally {
                  setSchedBusy(null);
                }
              }}>
              {schedBusy === 'starting' ? 'Starting…' : 'Start'}
            </button>
          ) : (
            <button className="btn-ghost" title={TIP.stop} disabled={!!schedBusy}
              onClick={async () => {
                setSchedBusy('stopping');
                try {
                  push('info', 'Stopping — waiting for in-flight '
                              + 'sessions to close Chromium cleanly '
                              + '(2-5s so no orphan browsers remain).');
                  const r = await runAction(push, 'Stop scheduler',
                                             () => api.schedStop());
                  if (r) refresh();
                } finally {
                  setSchedBusy(null);
                }
              }}>
              {schedBusy === 'stopping' ? 'Stopping…' : 'Stop'}
            </button>
          )}
          <label className="flex items-center gap-1 text-xs text-slate-400"
            title={TIP.headless}>
            <input type="checkbox" checked={headless}
              onChange={e => toggleHeadless(e.target.checked)} />
            headless
          </label>
          <label className="flex items-center gap-1" title={TIP.concurrency}>
            <span className="text-xs text-slate-400">concurrency</span>
            <input type="number" min={1} max={20}
              value={concurrency}
              onChange={e => setConcurrency(+e.target.value)}
              className="input w-20" />
          </label>
        </div>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <KPI label="Sessions (24h)" value={stats.sessions} tip={TIP.sessions} />
        <KPI label="Impressions" value={stats.impressions} tip={TIP.impressions} />
        <KPI label="Smartlink clicks" value={stats.smartlink_clicks} tip={TIP.smartlink_clicks} />
        <KPI label="Revenue est."
          value={'$' + (stats.revenue_estimate || 0).toFixed(2)}
          tip={TIP.revenue} />
      </div>

      <div className="panel">
        <div className="text-sm text-slate-400 mb-2">Queue</div>
        <div className="flex gap-6">
          <div title={TIP.queue_pending}>pending: <b>{sched.queue?.pending ?? 0}</b></div>
          <div title={TIP.queue_inflight}>inflight: <b>{sched.queue?.inflight ?? 0}</b></div>
          <div title={TIP.queue_ok}>ok: <b className="text-accent">{sched.queue?.ok ?? 0}</b></div>
          <div title={TIP.queue_err}>err: <b className="text-danger">{sched.queue?.err ?? 0}</b></div>
        </div>
      </div>
    </div>
  );
}

function KPI({ label, value, tip }: { label: string; value: any; tip?: string }) {
  return (
    <div className="panel" title={tip}>
      <div className="text-slate-400 text-sm">{label}</div>
      <div className="text-3xl font-bold mt-1">{value}</div>
    </div>
  );
}
