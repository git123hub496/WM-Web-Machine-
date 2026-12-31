const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");

const PORT = 8765;
const URL = `http://127.0.0.1:${PORT}`;
let backend = null;
let mainWindow = null;

function backendExecutable() {
  const name = process.platform === "win32" ? "avm-backend.exe" : "avm-backend";
  return path.join(process.resourcesPath, "backend", name);
}

function startBackend() {
  if (app.isPackaged) {
    const exe = backendExecutable();
    if (!fs.existsSync(exe)) throw new Error("AVM backend bundle is missing: " + exe);
    backend = spawn(exe, ["--host", "127.0.0.1", "--port", String(PORT)], {
      windowsHide: true, stdio: "ignore"
    });
  } else {
    const root = path.join(__dirname, "..");
    const python = process.platform === "win32" ? "py" : "python3";
    const args = process.platform === "win32"
      ? ["-3", "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", String(PORT)]
      : ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", String(PORT)];
    backend = spawn(python, args, { cwd: root, windowsHide: true, stdio: "ignore" });
  }
  backend.on("error", err => dialog.showErrorBox("AVM backend failed", err.message));
}

async function waitForBackend() {
  for (let i = 0; i < 60; i++) {
    try {
      const response = await fetch(URL + "/api/host");
      if (response.ok) return;
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("AVM's local VM service did not start. Check the app logs and try again.");
}

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280, height: 850, minWidth: 900, minHeight: 620,
    title: "AVM — Adrian's Virtual Machines",
    backgroundColor: "#0b1020",
    autoHideMenuBar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  await mainWindow.loadURL(URL);
}

app.whenReady().then(async () => {
  try {
    startBackend();
    await waitForBackend();
    await createWindow();
  } catch (error) {
    dialog.showErrorBox("AVM could not start", error.message);
    app.quit();
  }
});

app.on("before-quit", () => {
  if (backend && !backend.killed) backend.kill();
});
app.on("window-all-closed", () => app.quit());
