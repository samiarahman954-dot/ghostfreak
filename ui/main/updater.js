// Lightweight auto-updater: on launch, poll GitHub Releases for a newer
// version, offer to download it. No electron-updater — that one needs
// code-signing + a private update server. This one uses the public
// Releases API and just opens the download URL in the chef's browser
// for them to run the installer. Simple, no surprise auto-installs.

const { dialog, shell, app, net } = require('electron');

const REPO = 'samiarahman954-dot/ghosttraffic';
const CHECK_URL = `https://api.github.com/repos/${REPO}/releases/latest`;

function cmp(a, b) {
  const pa = a.replace(/^v/, '').split('.').map(Number);
  const pb = b.replace(/^v/, '').split('.').map(Number);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const na = pa[i] || 0, nb = pb[i] || 0;
    if (na !== nb) return na - nb;
  }
  return 0;
}

function fetchJson(url) {
  return new Promise((resolve, reject) => {
    const req = net.request({ url, redirect: 'follow' });
    req.setHeader('User-Agent', 'GhostTraffic-Updater');
    req.setHeader('Accept', 'application/vnd.github+json');
    let body = '';
    req.on('response', (res) => {
      res.on('data', (c) => { body += c.toString(); });
      res.on('end', () => {
        try { resolve(JSON.parse(body)); }
        catch (e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.end();
  });
}

async function checkForUpdate() {
  try {
    const latest = await fetchJson(CHECK_URL);
    const current = app.getVersion();
    if (!latest.tag_name) return;
    if (cmp(latest.tag_name, current) <= 0) return;

    const asset = (latest.assets || []).find(
      (a) => a.name && a.name.endsWith('.exe'));
    if (!asset) return;

    const choice = await dialog.showMessageBox({
      type: 'info',
      title: 'GhostTraffic update available',
      message: `Version ${latest.tag_name} is out (you're on ${current}).`,
      detail: 'Download the new installer now? GhostTraffic will keep ' +
              'running while you install.',
      buttons: ['Download', 'Later'],
      defaultId: 0,
      cancelId: 1,
    });
    if (choice.response === 0) {
      shell.openExternal(asset.browser_download_url);
    }
  } catch (e) {
    // Offline, GitHub rate-limited, parse error — silent.
    console.log('[updater] skipped:', e.message || e);
  }
}

module.exports = { checkForUpdate };
