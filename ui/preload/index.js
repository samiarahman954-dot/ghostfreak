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
  apiToken: readToken(),
  // Reread the token on demand — the backend may have created it just as
  // the UI was opening.
  rereadToken: () => readToken(),
  logs: () => ipcRenderer.invoke('gt:logs'),
});
