# WM Web Machine

WM Web Machine is a browser-based control panel for virtual machines. Run the launcher from a terminal; it downloads/updates this repository, starts the local web server, and opens the dashboard in your normal browser. You do **not** install a separate desktop application.

## Quick start (Linux / Chromebook Linux / macOS)

Paste this entire command into the terminal:

```bash
if [ -d WM-Web-Machine-/.git ]; then
  cd WM-Web-Machine- && git pull --ff-only
else
  git clone https://github.com/git123hub496/WM-Web-Machine-.git && cd WM-Web-Machine-
fi
bash start.sh
```

The command clones the GitHub repository the first time. On later runs it pulls the newest changes before starting. The launcher creates a Python virtual environment for the app's dependencies, starts the web server, and opens:

**Debian / Chromebook Linux prerequisite:** if setup reports that `ensurepip` or `venv` is unavailable, install the matching package first. For Python 3.13, run:

```bash
sudo apt update && sudo apt install -y python3.13-venv
rm -rf .venv
bash start.sh
```

If your terminal reports a different Python version, install `python3-venv` or the matching `python3.X-venv` package instead.

`http://127.0.0.1:8765`

Keep the terminal open while using the dashboard. Press **Ctrl+C** in that terminal to stop it.

### Chromebook

1. Open **Settings → About ChromeOS → Developers → Linux development environment** and turn it on if it is not already enabled.
2. Open the **Terminal** app.
3. Paste the Quick start command above.
4. When the server starts, WM Web Machine opens in Chrome. If it does not open automatically, visit `http://127.0.0.1:8765`.

This runs the dashboard as a website in Chrome; it does not install a Chrome app or require you to install a PWA.

## What is needed to run actual virtual machines?

Opening the dashboard only needs Python 3 and the small Python dependencies installed by `start.sh`. To boot a real guest OS, the host environment must also provide a compatible QEMU build and `qemu-img`; Linux hardware acceleration additionally needs accessible `/dev/kvm`. The launcher does not install QEMU or change BIOS/UEFI settings. On ChromeOS, QEMU/KVM availability inside the Linux environment depends on the device and ChromeOS configuration.

The browser UI alone cannot run a full Windows, ChromeOS Flex, Ubuntu, or Fedora VM on GitHub Pages. Real VMs need a host with QEMU or a remote virtualization server. This repository's current VM backend runs QEMU on the same machine as the web server; it is not a cloud VM service.

## Windows

Use PowerShell or Command Prompt from a cloned repository:

```bat
git pull
run-windows.bat
```

The Windows launcher creates a Python virtual environment, installs the Python requirements, starts the server, and opens the browser.

## Current limitations

- Windows 11 Secure Boot and persistent TPM 2.0 provisioning are not complete; do not treat the Windows 11 profile as install-ready.
- Windows 10 has not been validated.
- ChromeOS Flex is not an officially supported QEMU guest and is blocked from launch.
- Audio streaming, snapshots, USB passthrough, shared folders, bridge networking, and automatic nested-virtualization setup are not implemented.
- The display path depends on a QEMU build compiled with VNC WebSocket support and has not been validated across all host platforms.
- The Keyboard Lock API cannot override OS-reserved shortcuts. The escape combination is best-effort, not guaranteed.

## Data and security

VM metadata, disks, logs, and downloaded images are stored under `~/.wm-web-machine`. The API binds to loopback (`127.0.0.1`); do not expose it to your LAN or the public internet. Imported image paths are read by the local service, so only import images you trust.
