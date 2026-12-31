const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("avmDesktop", {
  chooseIso: () => ipcRenderer.invoke("avm:choose-iso")
});
