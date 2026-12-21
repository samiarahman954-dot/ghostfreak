import React, { useEffect, useRef, useState } from 'react';
import { api, wsUrl } from '../api';

interface LogRec {
  ts: number; level: string; logger: string; msg: string;
}

const LEVEL_COLOR: Record<string, string> = {
  DEBUG: 'text-slate-500',
  INFO: 'text-slate-300',
  WARNING: 'text-warn',
  ERROR: 'text-danger',
  CRITICAL: 'text-danger font-bold',
};

export function Logs() {
  const [rows, setRows] = useState<LogRec[]>([]);
  const [filter, setFilter] = useState('');
  const [paused, setPaused] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // seed with recent snapshot
    api.logsSnapshot().then(r => setRows(r.items || [])).catch(() => {});
    // open stream
    const ws = new WebSocket(wsUrl('/ws/logs'));
    wsRef.current = ws;
    ws.onmessage = (evt) => {
      if (paused) return;
      const rec: LogRec = JSON.parse(evt.data);
      setRows(prev => {
        const next = [...prev, rec];
        return next.length > 1500 ? next.slice(-1500) : next;
      });
    };
    ws.onerror = () => { /* server drops on auth fail; ignore */ };
    return () => { ws.close(); };
  }, [paused]);

  useEffect(() => {
    if (!paused) bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [rows, paused]);

  const filtered = filter
    ? rows.filter(r => (r.msg + r.logger).toLowerCase()
                        .includes(filter.toLowerCase()))
    : rows;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold">Logs</h1>
        <input className="input flex-1 max-w-xl"
          placeholder="filter..." value={filter}
          onChange={e => setFilter(e.target.value)} />
        <button className={paused ? 'btn' : 'btn-ghost'}
          onClick={() => setPaused(p => !p)}>
          {paused ? 'Resume' : 'Pause'}
        </button>
        <button className="btn-ghost" onClick={() => setRows([])}>Clear</button>
      </div>

      <div className="panel h-[70vh] overflow-y-auto font-mono text-xs">
        {filtered.map((r, i) => (
          <div key={i} className="flex gap-3 py-0.5">
            <span className="text-slate-500 shrink-0">
              {new Date(r.ts * 1000).toLocaleTimeString()}
            </span>
            <span className={(LEVEL_COLOR[r.level] || 'text-slate-400') + ' shrink-0'}>
              {r.level.padEnd(7)}
            </span>
            <span className="text-slate-500 shrink-0">{r.logger}:</span>
            <span className="text-slate-100 break-all">{r.msg}</span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
