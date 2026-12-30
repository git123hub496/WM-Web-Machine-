# WM Web Machine

Local-first VM manager with a FastAPI host service, QEMU profiles, and per-VM Chrome PWA launch pages.

## Requirements
- Python 3.10+
- QEMU (plus a platform accelerator: KVM, WHPX, or HVF)
- Optional: OVMF/edk2 firmware, swtpm, virtio drivers, libvirt, and platform USB tools

## Run
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```
Open http://127.0.0.1:8765 for the manager.

## Host setup
Run the matching script in `scripts/` with administrator/root privileges. Scripts check/install QEMU where supported; they do not silently change firmware, enable virtualization in BIOS, create privileged network bridges, or reboot your computer.

## Guest image policy
The catalog includes official vendor download pages. Ubuntu has a stable direct ISO URL. Microsoft and Google use dynamic or recovery-tool distribution flows, so Windows and ChromeOS Flex are intentionally manual-import entries until an official stable direct artifact URL is available. Use the Custom Image workflow for downloaded images.

## Security
The API binds to loopback only. Do not expose it to your LAN or the public internet. VM start is restricted to catalog profiles and image paths under the app data directory. QEMU still runs with the permissions of the logged-in user.

## Current limitations
- Chrome Keyboard Lock is best-effort and cannot override OS-reserved shortcuts.
- ChromeOS Flex is not a supported general-purpose QEMU guest; boot success is not guaranteed.
- Nested virtualization, USB passthrough, audio, snapshots, and shared folders depend on host OS, QEMU build, permissions, and guest drivers.
- The initial release provides QEMU process lifecycle and browser console scaffolding; it is not a production remote-desktop transport. Add a QEMU display bridge (WebRTC/SPICE gateway) before expecting interactive video/audio streaming.
