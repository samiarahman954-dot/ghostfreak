// Preload runs in the renderer's isolated context. It reads the API token
// from ~/.ghosttraffic/api_token (written by the backend on first start) and
// asks the main process for the live port — backend picks a new one if 8787
// is taken, so hardcoding here would break.

const { contextBridge, ipcRenderer } = require('electron');
const fs = require('fs');
const path = require('path');
const os = require('os');

function readToken() {
  if (process.env.GT_API_TOKEN) return process.env.GT_API_TOKEN;
  const p = path.join(os.homedir(), '.ghosttraffic', 'api_token');
  try { return fs.readFileSync(p, 'utf8').trim(); } catch (e) { return ''; }
}

contextBridge.exposeInMainWorld('gt', {
  // Fallback base — the renderer should call apiBase() for the live port
  // via the async IPC bridge after window open.
  apiBase: 'http://127.0.0.1:8787',
  apiBaseAsync: async () => {
    const p = await ipcRenderer.invoke('gt:port');
    return `http://127.0.0.1:${p}`;
  },
  // v0.12.107 — apiToken is a GETTER (re-reads on every access) not a
  // frozen value. Earlier builds captured the token file ONCE at
  // preload time, so if the backend hadn't written it yet the renderer
  // held an empty string forever and every call hit 401. The
  // GT_SKIP_TOKEN_FOR_LOCALHOST env flag existed only to paper over
  // this race — not needed now the token is read fresh.
  get apiToken() { return readToken(); },
  rereadToken: () => readToken(),
  logs: () => ipcRenderer.invoke('gt:logs'),
});
