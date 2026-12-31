# AVM — Adrian's Virtual Machines

AVM is a **local website** served by Python and FastAPI. It runs in a normal browser tab at `http://localhost:8765`. It is not an Electron application, desktop wrapper, PWA, or browser-installable app.

## Run AVM on Linux / Chromebook Linux

Install Python dependencies and start the local web server:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Then open **http://localhost:8765** in Chrome. Keep the terminal/server running while using AVM. Press the Fullscreen button in AVM to enter or leave browser fullscreen. While viewing a guest, use **Fullscreen VM** to expand the guest display.

## Update an existing checkout

```bash
git pull origin main
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

If port 8765 is already in use, stop the existing AVM server before starting another one.

## Features

- Left sidebar lists virtual machines and provides New VM, Open, Start, and Stop.
- Responsive layout for desktop and smaller screens.
- Fullscreen for the AVM website and for an open VM display.
- Browser file picker imports ISO and virtual disk images into AVM's local data directory.
- OS catalog is loaded from this repository's GitHub-hosted `backend/catalog.json`, with a bundled offline fallback.
- Host CPU architecture is detected so matching guest downloads are shown first.

## VM engine requirements

Running guest operating systems requires QEMU and `qemu-img` on the host. Linux hardware acceleration needs accessible `/dev/kvm`; Windows and macOS require compatible QEMU accelerator support. On Chromebooks, nested virtualization and KVM access depend on the device and ChromeOS Linux environment.

## Data and security

VM metadata, disks, logs, and downloaded images are stored under `~/.wm-web-machine`. The backend binds to loopback only. Do not expose it to the LAN or public internet. Only import guest images you trust.

## Current limitations

- Windows 11 Secure Boot and persistent TPM 2.0 provisioning are not complete.
- ChromeOS recovery media is device-specific and is not a generic QEMU guest.
- Apple Silicon macOS restore images are not supported by this QEMU guest path.
- Audio streaming, snapshots, USB passthrough, shared folders, bridge networking, and automatic nested-virtualization setup are not implemented.
- The QEMU VNC WebSocket display path requires a QEMU build compiled with VNC WebSocket support.
