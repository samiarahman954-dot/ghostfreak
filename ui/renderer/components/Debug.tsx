import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { useToast, runAction } from '../toast';

// Debug tab — live error feed. Any backend route exception, logger WARNING
// or ERROR, and any frontend JS error lands here. Each row has a "Copy for
// support" button that serialises the whole record (traceback, context,
// time) so chef can paste one block when asking for help.

interface Rec {
  id: string;
  ts: number;
  source: string;
  level: string;
  kind: string;
  message: string;
  detail: any;
  stack?: string | null;
}

const LEVEL_COLOR: Record<string, string> = {
  error: 'text-danger',
  warning: 'text-warn',
  info: 'text-slate-300',
};

const SOURCE_COLOR: Record<string, string> = {
  route:   'bg-red-900 text-red-200',
  log:     'bg-amber-900 text-amber-200',
  client:  'bg-sky-900 text-sky-200',
  backend: 'bg-fuchsia-900 text-fuchsia-200',
};

export function Debug() {
  const { push } = useToast();
  const [rows, setRows] = useState<Rec[]>([]);
  const [sys, setSys] = useState<any>({});
  const [filter, setFilter] = useState('');
  const [level, setLevel] = useState<string>('');
  const [source, setSource] = useState<string>('');
  const [open, setOpen] = useState<string | null>(null);

  async function refresh() {
    const r = await runAction(push, 'Load debug events',
      () => api.debugErrors(level, source), { silent: true });
    if (r) setRows(r.items || []);
    const s = await runAction(push, 'Load system info',
      () => api.debugSystem(), { silent: true });
    if (s) setSys(s);
  }

  useEffect(() => { refresh(); const t = setInterval(refresh, 3000);
                    return () => clearInterval(t); }, [level, source]);

  const filtered = filter
    ? rows.filter(r => (r.message + r.kind + (r.stack || ''))
        .toLowerCase().includes(filter.toLowerCase()))
    : rows;

  async function doClear() {
    const r = await runAction(push, 'Clear debug feed',
      () => api.debugClear());
    if (r) refresh();
  }

  function copyRow(r: Rec) {
    const txt = [
      `[${new Date(r.ts * 1000).toISOString()}] ${r.source}/${r.level}/${r.kind}`,
      r.message,
      '--- detail ---',
      JSON.stringify(r.detail, null, 2),
      r.stack ? '--- stack ---' : '',
      r.stack || '',
    ].filter(Boolean).join('\n');
    navigator.clipboard?.writeText(txt).then(
      () => push('ok', 'Copied — paste to support'),
      () => push('info', txt.slice(0, 400)));
  }

  function copyAll() {
    const txt = [
      `GhostTraffic v${sys.version || '?'}  ${new Date().toISOString()}`,
      `platform: ${sys.platform}    python: ${sys.python}    user: ${sys.user}`,
      `gt_home: ${sys.gt_home}    db: ${sys.database_url}`,
      `ram: ${sys.ram?.available_mb}MB free / ${sys.ram?.total_mb}MB total`,
      `env keys set: ${(sys.env_keys_set || []).join(', ')}`,
      `pool running: ${sys.pool_running}`,
      `=== ${filtered.length} debug events ===`,
      ...filtered.slice(0, 50).map(r =>
        `[${new Date(r.ts * 1000).toISOString()}] ${r.source}/${r.level}/${r.kind}: ${r.message}`
      ),
    ].join('\n');
    navigator.clipboard?.writeText(txt).then(
      () => push('ok', `Copied system + ${Math.min(filtered.length, 50)} events`),
      () => push('info', 'copy failed — check console'));
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold">
          Debug
          <span className="text-xs text-slate-500 ml-3">live error feed</span>
        </h1>
        <input className="input flex-1 max-w-md"
          placeholder="filter messages/stack..."
          title="Substring filter against message + exception kind + stack trace."
          value={filter} onChange={e => setFilter(e.target.value)} />
        <select className="input w-32" value={level}
          title="Only error / warning."
          onChange={e => setLevel(e.target.value)}>
          <option value="">all levels</option>
          <option value="error">error</option>
          <option value="warning">warning</option>
        </select>
        <select className="input w-32" value={source}
          title="route = HTTP handler. log = backend WARNING+. client = UI JS. backend = startup."
          onChange={e => setSource(e.target.value)}>
          <option value="">all sources</option>
          <option value="route">route</option>
          <option value="log">log</option>
          <option value="client">client</option>
          <option value="backend">backend</option>
        </select>
        <button className="btn-ghost" onClick={refresh}
          title="Re-fetch the error feed right now.">Refresh</button>
        <button className="btn-ghost" onClick={doClear}
          title="Clear the entire buffer. Only the in-memory ring is cleared — log files on disk are untouched.">
          Clear
        </button>
        <button className="btn" onClick={copyAll}
          title="Copy system info + the last 50 filtered events to the clipboard. Paste into chat when asking for help.">
          Copy for support
        </button>
      </div>

      {/* System info banner */}
      <div className="panel text-xs font-mono text-slate-300 space-y-1">
        <div>v{sys.version || '?'} · {sys.platform || '?'} · Python {sys.python || '?'}</div>
        <div>GT_HOME: <span className="text-slate-200">{sys.gt_home || '(unset)'}</span></div>
        <div>DB: <span className="text-slate-200 break-all">{sys.database_url || '?'}</span></div>
        <div>RAM: {sys.ram?.available_mb ?? '?'} MB free / {sys.ram?.total_mb ?? '?'} MB total</div>
        <div>Pool running: {sys.pool_running ? 'yes' : 'no'}  |  Env keys set: {(sys.env_keys_set || []).length}</div>
      </div>

      {/* Event list */}
      <div className="panel h-[55vh] overflow-y-auto font-mono text-xs space-y-1">
        {filtered.length === 0 && (
          <div className="text-slate-500 text-sm">
            No errors recorded. Everything that fails anywhere (backend routes,
            WARNING+ logs, UI JS errors) will show up here within 3 seconds.
          </div>
        )}
        {filtered.map(r => (
          <div key={r.id} className="border-b border-border pb-1">
            <div className="flex gap-2 items-center">
              <span className="text-slate-500 shrink-0">
                {new Date(r.ts * 1000).toLocaleTimeString()}
              </span>
              <span className={'px-1 rounded shrink-0 ' + (SOURCE_COLOR[r.source] || 'bg-slate-800')}>
                {r.source}
              </span>
              <span className={(LEVEL_COLOR[r.level] || '') + ' shrink-0 uppercase'}>
                {r.level}
              </span>
              <span className="text-slate-400 shrink-0">{r.kind}</span>
              <span className="text-slate-100 break-all flex-1">{r.message}</span>
              <button className="btn-ghost text-[10px] px-2"
                onClick={() => setOpen(open === r.id ? null : r.id)}>
                {open === r.id ? '▲' : '▼'}
              </button>
              <button className="btn-ghost text-[10px] px-2" onClick={() => copyRow(r)}>
                copy
              </button>
            </div>
            {open === r.id && (
              <div className="pl-14 mt-1 text-slate-400 text-[11px]">
                {Object.keys(r.detail || {}).length > 0 && (
                  <pre className="whitespace-pre-wrap break-all">
                    detail: {JSON.stringify(r.detail, null, 2)}
                  </pre>
                )}
                {r.stack && (
                  <pre className="whitespace-pre-wrap break-all mt-1 text-slate-500">
                    {r.stack}
                  </pre>
                )}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
