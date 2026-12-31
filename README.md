# AVM — Adrian's Virtual Machines

AVM is a standalone desktop virtual-machine manager. It opens in its own application window (not a browser tab) and runs a private local VM service.

## Supported desktop targets

- Windows: NSIS installer (.exe)
- macOS: DMG (.dmg)
- Linux: AppImage and Debian package (.deb)
- ChromeOS / Chromebooks: Linux desktop package in the ChromeOS Linux development environment, when the device supports Linux apps. VM acceleration and nested virtualization are device-dependent.

## Install from a terminal

Installers are published as GitHub Releases after a version tag is built.

### Linux / Chromebook Linux

```bash
git clone https://github.com/git123hub496/WM-Web-Machine-.git avm-installer && cd avm-installer && bash install-linux.sh
```

### macOS

```bash
curl -fsSL https://raw.githubusercontent.com/git123hub496/WM-Web-Machine-/main/install-macos.sh | bash
```

### Windows PowerShell

```powershell
irm https://raw.githubusercontent.com/git123hub496/WM-Web-Machine-/main/install-windows.ps1 | iex
```

The Linux installer downloads the published Debian package when available. If a release has not been published yet, it clones or updates the source, installs build prerequisites, builds AVM locally, installs the resulting Debian package, and launches the desktop app. The macOS and Windows installers currently require published release assets.

## Build AVM from source

Requirements: Node.js 22+, npm, Python 3.12+, and the platform build tools required by Electron Builder.

```bash
npm install
python -m pip install -r requirements.txt pyinstaller
npm run dist
```

Packages are written to `release/`. GitHub Actions also builds Windows, macOS, and Linux packages. Push a version tag such as `v0.1.0` to publish the release assets.

## Architecture-matched OS downloads

AVM reads its OS catalog from this repository's GitHub-hosted `backend/catalog.json` (and uses the bundled copy when offline). It detects the host CPU architecture and only lists matching guest images, so ARM64 hosts are offered ARM64 images rather than x86-64 downloads.

Large operating-system images are downloaded directly from their official publishers, not copied into this GitHub repository. This avoids stale mirrors, licensing issues, and GitHub's release-asset size limits. AVM currently offers ARM64 Ubuntu Server, Fedora Workstation, and Debian installers. ChromeOS recovery media is Chromebook-model-specific and is not a generic VM ISO. Apple Silicon macOS uses Apple restore images and is not currently supported by AVM's QEMU guest installer.

## VM engine requirements

The AVM application shell is cross-platform, but running real guest operating systems requires a compatible QEMU installation and `qemu-img` on the host. Linux hardware acceleration needs accessible `/dev/kvm`; Windows and macOS require compatible QEMU accelerator support. AVM does not silently install hypervisors, alter BIOS/UEFI settings, or bypass platform restrictions.

On Chromebooks, Linux apps run inside a container/VM managed by ChromeOS. Some devices do not expose nested virtualization or KVM to that environment. AVM may open normally while hardware-accelerated guest VMs remain unavailable.

## Current feature limitations

- Windows 11 Secure Boot and persistent TPM 2.0 provisioning are not complete.
- Windows 10 has not been validated.
- ChromeOS Flex is not an officially supported QEMU guest and is blocked from launch.
- Audio streaming, snapshots, USB passthrough, shared folders, bridge networking, and automatic nested-virtualization setup are not implemented.
- The QEMU VNC WebSocket display path requires a QEMU build compiled with VNC WebSocket support.
- Keyboard Lock cannot override OS-reserved shortcuts.

## Data and security

VM metadata, disks, logs, and downloaded images are stored under `~/.wm-web-machine`. The backend binds to loopback only. Do not expose it to the LAN or public internet. Only import guest images you trust.
