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

// Supervisor: respawn the backend if it dies unexpectedly. Max 5 restarts
// in 10 min to avoid tight crash loops. Set _shuttingDown=true before a
// clean app quit so we don't fight the shutdown.
let _restarts = [];
let _shuttingDown = false;
const RESTART_WINDOW_MS = 10 * 60 * 1000;
const RESTART_MAX = 5;

function _canRestart() {
  const now = Date.now();
  _restarts = _restarts.filter(t => now - t < RESTART_WINDOW_MS);
  return _restarts.length < RESTART_MAX;
}

async function _onExit(code, sig) {
  if (_shuttingDown) return;
  if (code === 0) return;              // clean exit, nothing to do
  if (!_canRestart()) {
    _pushLog('[backend] respawn budget exhausted, giving up\n');
    return;
  }
  _restarts.push(Date.now());
  _pushLog(`[backend] auto-respawn (${_restarts.length}/${RESTART_MAX})\n`);
  await new Promise(r => setTimeout(r, 3000));
  try { await spawnBackend(); }
  catch (e) {
    _pushLog(`[backend] respawn failed: ${e.message || e}\n`);
  }
}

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
  // v0.12.107 — respect a user-set GT_API_PORT instead of force-pinning
  // to 8787. Earlier builds silently overrode anything chef set in their
  // OS env, so "my bot runs on 9090" never actually did.
  const startPort = parseInt(process.env.GT_API_PORT || '8787', 10) || 8787;
  child = spawn(exe, [], {
    env: Object.assign({}, process.env, { GT_API_PORT: String(startPort) }),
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
    _onExit(code, sig);
  });
  const port = await waitForBackend(startPort, 120000);
  _pushLog(`[backend] ready on port ${port}\n`);
  return port;
}

async function stopBackend() {
  _shuttingDown = true;   // tell supervisor not to respawn
  if (!child) return;
  try { child.kill('SIGTERM'); } catch (e) {}
  // Give it 3s to shut down cleanly, then SIGKILL
  await new Promise(r => setTimeout(r, 3000));
  try { if (child && !child.killed) child.kill('SIGKILL'); } catch (e) {}
  child = null;
}

module.exports = { spawnBackend, stopBackend, recentLogs,
                    port: () => chosenPort };
