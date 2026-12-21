// Global toast system — every API error surfaces here, never silent.
import React, { createContext, useCallback, useContext, useState } from 'react';

type Kind = 'ok' | 'err' | 'info';
interface Toast { id: number; kind: Kind; text: string; }

interface Ctx { push: (kind: Kind, text: string) => void; }
const ToastCtx = createContext<Ctx>({ push: () => {} });

let _idGen = 0;

export function ToastHost({ children }: { children: React.ReactNode }) {
  const [list, setList] = useState<Toast[]>([]);

  const push = useCallback((kind: Kind, text: string) => {
    const id = ++_idGen;
    setList(l => [...l, { id, kind, text }]);
    const ms = kind === 'err' ? 7000 : 3500;
    setTimeout(() => setList(l => l.filter(t => t.id !== id)), ms);
  }, []);

  return (
    <ToastCtx.Provider value={{ push }}>
      {children}
      <div className="fixed bottom-4 right-4 flex flex-col gap-2 z-50">
        {list.map(t => (
          <div key={t.id}
               className={'px-4 py-3 rounded-md shadow-lg min-w-[280px] max-w-[460px] ' +
                 (t.kind === 'err' ? 'bg-red-900/90 border border-red-600 text-red-100' :
                  t.kind === 'ok'  ? 'bg-emerald-900/90 border border-emerald-600 text-emerald-100' :
                                     'bg-slate-800/90 border border-slate-600 text-slate-100')}
               onClick={() => setList(l => l.filter(x => x.id !== t.id))}
               role="alert">
            <div className="text-sm">{t.text}</div>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function useToast() {
  return useContext(ToastCtx);
}

// Convenience wrapper so every component gets the same treatment.
export async function runAction<T>(push: (k: Kind, t: string) => void,
                                    label: string,
                                    fn: () => Promise<T>,
                                    opts?: { silent?: boolean }): Promise<T | null> {
  try {
    const r = await fn();
    if (!opts?.silent) push('ok', label + ' ✓');
    return r;
  } catch (e: any) {
    push('err', label + ' — ' + (e?.message || String(e)).slice(0, 220));
    return null;
  }
}
