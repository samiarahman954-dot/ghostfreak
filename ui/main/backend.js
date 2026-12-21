const { spawn } = require('child_process');
const path = require('path');
const net = require('net');

let child = null;

function backendPath() {
  if (process.env.VITE_DEV_URL) {
    return null;
  }
  const base = process.resourcesPath;
  const exe = process.platform === 'win32'
    ? 'ghosttraffic-backend.exe'
    : 'ghosttraffic-backend';
  return path.join(base, 'backend', exe);
}

function waitForPort(port, timeoutMs) {
  timeoutMs = timeoutMs || 30000;
  return new Promise((resolve, reject) => {
    const started = Date.now();
    (function probe() {
      const s = net.createConnection(port, '127.0.0.1');
      s.once('connect', () => { s.end(); resolve(); });
      s.once('error', () => {
        s.destroy();
        if (Date.now() - started > timeoutMs) {
          return reject(new Error('backend did not start in time'));
        }
        setTimeout(probe, 400);
      });
    })();
  });
}

async function spawnBackend() {
  const exe = backendPath();
  if (!exe) {
    console.log('[backend] dev mode -- expecting manual ghosttraffic api');
    return;
  }
  child = spawn(exe, [], {
    env: Object.assign({}, process.env, { GT_API_PORT: '8787' }),
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  });
  child.stdout.on('data', (b) => process.stdout.write('[backend] ' + b));
  child.stderr.on('data', (b) => process.stderr.write('[backend] ' + b));
  await waitForPort(8787);
  console.log('[backend] ready on 8787');
}

async function stopBackend() {
  if (!child) return;
  try { child.kill('SIGTERM'); } catch (e) {}
  child = null;
}

module.exports = { spawnBackend, stopBackend };
