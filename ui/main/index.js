const { app, BrowserWindow, shell } = require('electron');
const path = require('path');
const { spawnBackend, stopBackend } = require('./backend');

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

app.whenReady().then(async () => {
  await spawnBackend();
  await createWindow();
});

app.on('window-all-closed', async () => {
  await stopBackend();
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});
