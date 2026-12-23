const { app, BrowserWindow, dialog, ipcMain, shell } = require('electron');
const path = require('path');
const { spawnBackend, stopBackend, recentLogs, port } = require('./backend');
const { checkForUpdate } = require('./updater');

let win = null;

async function createWindow() {
  win = new BrowserWindow({
    width: 1240,
    height: 820,
    minWidth: 960,
    minHeight: 640,
    backgroundColor: '#0b0d12',
    title: 'GhostTraffic',
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  const devURL = process.env.VITE_DEV_URL;
  if (devURL) {
    await win.loadURL(devURL);
    win.webContents.openDevTools({ mode: 'detach' });
  } else {
    await win.loadFile(path.join(__dirname, '../renderer-dist/index.html'));
  }
}

// IPC: Renderer asks the main process for the live backend port and the
// recent log ring. Preload exposes both via contextBridge.
ipcMain.handle('gt:port', () => port());
ipcMain.handle('gt:logs', () => recentLogs().join(''));

async function startup() {
  try {
    await spawnBackend();
  } catch (e) {
    // Backend failed to come up — show a readable error, let chef copy it.
    dialog.showErrorBox(
      'GhostTraffic backend failed to start',
      String(e && e.message || e) + '\n\n' +
      'Recent backend log:\n' +
      recentLogs().slice(-20).join('')
    );
    app.quit();
    return;
  }
  await createWindow();
  // 10s delay so the UI is up before a dialog can fire; silent if offline.
  setTimeout(() => { checkForUpdate().catch(() => {}); }, 10000);
}

app.whenReady().then(startup);

app.on('window-all-closed', async () => {
  await stopBackend();
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});

app.on('before-quit', async () => {
  await stopBackend();
});
