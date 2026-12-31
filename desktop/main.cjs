const { app, BrowserWindow, dialog, shell, ipcMain } = require("electron");
const { spawn } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");
const { autoUpdater } = require("electron-updater");

const PORT = 8765;
const URL = `http://127.0.0.1:${PORT}`;
let backend = null;
let mainWindow = null;
let backendLog = null;

ipcMain.handle("avm:choose-iso", async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    title: "Choose an installation image", properties: ["openFile"],
    filters: [
      { name: "Virtual machine images", extensions: ["iso", "img", "qcow2", "raw", "vhd", "vhdx"] },
      { name: "All files", extensions: ["*"] }
    ]
  });
  if (result.canceled || !result.filePaths.length) return null;
  return result.filePaths[0];
});

function logFile() {
  return path.join(app.getPath("userData"), "avm-backend.log");
}

function backendExecutable() {
  const name = process.platform === "win32" ? "avm-backend.exe" : "avm-backend";
  return path.join(process.resourcesPath, "backend", name);
}

function startBackend() {
  const logPath = logFile();
  fs.mkdirSync(path.dirname(logPath), { recursive: true });
  backendLog = fs.createWriteStream(logPath, { flags: "a" });
  backendLog.write("\n\n[AVM] Starting backend " + new Date().toISOString() + "\n");
  if (app.isPackaged) {
    const exe = backendExecutable();
    if (!fs.existsSync(exe)) throw new Error("AVM backend bundle is missing: " + exe);
    backend = spawn(exe, ["--host", "127.0.0.1", "--port", String(PORT)], {
      windowsHide: true, stdio: ["ignore", "pipe", "pipe"]
    });
  } else {
    const root = path.join(__dirname, "..");
    const python = process.platform === "win32" ? "py" : "python3";
    const args = process.platform === "win32"
      ? ["-3", "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", String(PORT)]
      : ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", String(PORT)];
    backend = spawn(python, args, { cwd: root, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
  }
  backend.stdout?.pipe(backendLog, { end: false });
  backend.stderr?.pipe(backendLog, { end: false });
  backend.on("error", err => {
    backendLog.write("[AVM spawn error] " + err.stack + "\n");
    dialog.showErrorBox("AVM backend failed", err.message);
  });
  backend.on("exit", (code, signal) => backendLog.write(`[AVM backend exit] code=${code} signal=${signal}\n`));
}

async function waitForBackend() {
  for (let i = 0; i < 60; i++) {
    try {
      const response = await fetch(URL + "/api/host");
      if (response.ok) return;
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("AVM's local VM service did not start. Backend log: " + logFile());
}

function setupUpdates() {
  if (!app.isPackaged) return;
  autoUpdater.autoDownload = true;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.on("update-available", info => {
    if (mainWindow) mainWindow.webContents.send("avm:update", { status: "downloading", version: info.version });
  });
  autoUpdater.on("update-downloaded", info => {
    if (mainWindow) {
      const choice = dialog.showMessageBoxSync(mainWindow, {
        type: "info", buttons: ["Restart and install", "Later"], defaultId: 0,
        message: "AVM update " + info.version + " is ready.",
        detail: "Save your work before restarting AVM."
      });
      if (choice === 0) autoUpdater.quitAndInstall();
    }
  });
  autoUpdater.on("error", err => {
    if (mainWindow) mainWindow.webContents.send("avm:update", { status: "error", message: err.message });
  });
  setTimeout(() => autoUpdater.checkForUpdates().catch(err => {
    backendLog?.write("[AVM updater] " + err.message + "\n");
  }), 8000);
}

async function createWindow() {
  const { width, height } = require("electron").screen.getPrimaryDisplay().workAreaSize;
  mainWindow = new BrowserWindow({
    width: Math.min(1280, Math.max(760, width - 80)),
    height: Math.min(850, Math.max(560, height - 80)),
    minWidth: 480, minHeight: 420,
    title: "AVM — Adrian's Virtual Machines",
    backgroundColor: "#0b1020",
    autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, "preload.cjs"), contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("http://127.0.0.1:8765/")) return { action: "allow" };
    shell.openExternal(url);
    return { action: "deny" };
  });
  await mainWindow.loadURL(URL);
}

app.whenReady().then(async () => {
  try {
    startBackend();
    await waitForBackend();
    await createWindow();
    setupUpdates();
  } catch (error) {
    dialog.showErrorBox("AVM could not start", error.message + "\n\nBackend log: " + logFile());
    app.quit();
  }
});

app.on("before-quit", () => {
  if (backend && !backend.killed) backend.kill();
  backendLog?.end();
});
app.on("window-all-closed", () => app.quit());
