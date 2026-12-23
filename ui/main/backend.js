// Backend process controller for the Electron main thread.
// - Tries port 8787 first; if the backend_entry chose a different port
//   (in case of conflict), reads ~/.ghosttraffic/port.
// - Generous wait window (120s) because the lifespan performs DB init +
//   an optional one-time Chromium install on first run.
// - Streams backend stdout/stderr into the renderer via a tiny ring buffer
//   so a packaging/path bug surfaces in the UI's Logs tab instead of
//   silently freezing the Electron window.

const { spawn } = require('child_process');
const path = require('path');
const net = require('net');
const fs = require('fs');
const os = require('os');

let child = null;
let chosenPort = 8787;
const _ring = [];
const RING_MAX = 2000;

function _pushLog(line) {
  _ring.push(line);
  if (_ring.length > RING_MAX) _ring.splice(0, _ring.length - RING_MAX);
}

function recentLogs() { return _ring.slice(-500); }

function backendPath() {
  if (process.env.VITE_DEV_URL) return null;
  const exe = process.platform === 'win32'
    ? 'ghosttraffic-backend.exe'
    : 'ghosttraffic-backend';
  return path.join(process.resourcesPath, 'backend', exe);
}

function readPortFile() {
  try {
    const p = path.join(os.homedir(), '.ghosttraffic', 'port');
    const txt = fs.readFileSync(p, 'utf8').trim();
    const n = parseInt(txt, 10);
    if (!Number.isNaN(n) && n > 0 && n < 65536) return n;
  } catch (e) { /* no port file yet */ }
  return null;
}

function probePort(port, timeoutMs) {
  return new Promise((resolve) => {
    const s = net.createConnection({ port, host: '127.0.0.1' });
    const t = setTimeout(() => { s.destroy(); resolve(false); }, timeoutMs);
    s.once('connect', () => { clearTimeout(t); s.end(); resolve(true); });
    s.once('error', () => { clearTimeout(t); s.destroy(); resolve(false); });
  });
}

async function waitForBackend(initialPort, timeoutMs) {
  timeoutMs = timeoutMs || 120000;
  const start = Date.now();
  let port = initialPort;
  while (Date.now() - start < timeoutMs) {
    // Re-read the port file each iteration — backend may have picked a new
    // port if 8787 was occupied.
    const fromFile = readPortFile();
    if (fromFile) port = fromFile;
    if (await probePort(port, 2000)) {
      chosenPort = port;
      return port;
    }
    await new Promise(r => setTimeout(r, 1000));
  }
  throw new Error(`backend did not open port ${port} within ${timeoutMs}ms. ` +
                  `Last ${Math.min(10, _ring.length)} log lines:\n` +
                  _ring.slice(-10).join(''));
}

async function spawnBackend() {
  const exe = backendPath();
  if (!exe) {
    console.log('[backend] dev mode — expecting manual `ghosttraffic api`');
    chosenPort = parseInt(process.env.GT_API_PORT || '8787', 10);
    return chosenPort;
  }
  if (!fs.existsSync(exe)) {
    const msg = `backend binary missing at ${exe}. Installer did not bundle ` +
                `the backend correctly. Reinstall or rebuild from source.`;
    _pushLog('[backend] FATAL: ' + msg + '\n');
    throw new Error(msg);
  }
  // Wipe any stale port file from a previous crashed run — otherwise the
  // probe loop connects to a dead port and hangs until timeout.
  try {
    const stale = path.join(os.homedir(), '.ghosttraffic', 'port');
    if (fs.existsSync(stale)) fs.unlinkSync(stale);
  } catch (e) { /* ignore */ }
  _pushLog('[backend] spawning ' + exe + '\n');
  child = spawn(exe, [], {
    env: Object.assign({}, process.env, { GT_API_PORT: '8787' }),
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  });
  child.stdout.on('data', (b) => {
    const s = '[backend] ' + b;
    _pushLog(s);
    process.stdout.write(s);
  });
  child.stderr.on('data', (b) => {
    const s = '[backend] ' + b;
    _pushLog(s);
    process.stderr.write(s);
  });
  child.on('exit', (code, sig) => {
    _pushLog(`[backend] exited code=${code} sig=${sig}\n`);
  });
  const port = await waitForBackend(8787, 120000);
  _pushLog(`[backend] ready on port ${port}\n`);
  return port;
}

async function stopBackend() {
  if (!child) return;
  try { child.kill('SIGTERM'); } catch (e) {}
  // Give it 3s to shut down cleanly, then SIGKILL
  await new Promise(r => setTimeout(r, 3000));
  try { if (child && !child.killed) child.kill('SIGKILL'); } catch (e) {}
  child = null;
}

module.exports = { spawnBackend, stopBackend, recentLogs,
                    port: () => chosenPort };
