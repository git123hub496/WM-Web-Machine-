# WM Web Machine

An experimental, local-first QEMU manager with a FastAPI dashboard and per-VM Chrome PWA windows.

## What currently works
- Host OS/architecture/RAM detection and a basic QEMU/KVM/HVF/WHPX probe.
- VM metadata creation and QEMU process start/stop.
- QCOW2 disk creation.
- Ubuntu ISO download job with progress reporting (verify the downloaded ISO against Ubuntu's published SHA256SUMS before use).
- QEMU VNC-over-WebSocket display path and a noVNC browser client (loads noVNC from jsDelivr, so the PWA needs internet access for that client).
- Per-VM manifest and fullscreen/Keyboard Lock best-effort controls.

## Not production-complete
- Windows 11 Secure Boot + persistent TPM 2.0 provisioning is not complete; do not treat the Windows 11 profile as install-ready.
- Windows 10 may need a different disk/controller/driver profile and has not been validated.
- ChromeOS Flex is not an officially supported QEMU guest and is blocked from launch in this build.
- Audio streaming, snapshots, USB passthrough, shared folders, bridge networking, and automatic nested-virtualization setup are not implemented.
- The display path depends on a QEMU build compiled with VNC WebSocket support. It has not been tested across all host platforms.
- The Keyboard Lock API cannot override OS-reserved shortcuts. The escape combination is best-effort, not a guaranteed global host shortcut.

## Host requirements
- A real Windows, Linux, or macOS host where you can run a native Python service and QEMU.
- x86_64 or aarch64 guest image matching the host/guest profile.
- QEMU plus qemu-img. Linux hardware acceleration additionally requires accessible /dev/kvm. Windows requires a QEMU build with WHPX support and Windows Hypervisor Platform enabled. macOS uses HVF where supported.
- UEFI firmware and TPM packages are needed for a properly configured Windows 11 VM; those are not fully provisioned by this release.

A Chromebook running only ChromeOS cannot run this app as a normal website and cannot assume KVM access from the Linux development container. Check that QEMU and /dev/kvm are available inside the Linux environment before expecting hardware-accelerated VMs.

## Install and run
```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765.

Run the matching script in `scripts/` to install QEMU where supported. Review scripts before running them with administrator/root privileges. They do not change BIOS/UEFI settings or enable nested virtualization.

## Data and security
VM metadata, disks, logs, and downloaded images are stored under `~/.wm-web-machine`. The API binds to loopback. Do not expose it to your LAN or the public internet. Imported image paths are read by the local service, so only import images you trust.
