const { contextBridge } = require('electron');
const fs = require('fs');
const path = require('path');
const os = require('os');

function readToken() {
  if (process.env.GT_API_TOKEN) return process.env.GT_API_TOKEN;
  const p = path.join(os.homedir(), '.ghosttraffic', 'api_token');
  try { return fs.readFileSync(p, 'utf8').trim(); } catch (e) { return ''; }
}

contextBridge.exposeInMainWorld('gt', {
  apiBase: 'http://127.0.0.1:8787',
  apiToken: readToken(),
});
