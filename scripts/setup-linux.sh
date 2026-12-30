#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID -ne 0 ]]; then echo "Run with sudo: sudo $0"; exit 1; fi
if command -v apt-get >/dev/null; then apt-get update; apt-get install -y qemu-system-x86 qemu-utils ovmf swtpm virt-manager
elif command -v dnf >/dev/null; then dnf install -y qemu-kvm qemu-img edk2-ovmf swtpm
elif command -v pacman >/dev/null; then pacman -Sy --needed qemu-full edk2-ovmf swtpm
else echo "Unsupported package manager; install QEMU, qemu-img, OVMF and swtpm manually."; exit 2; fi
if [[ -e /dev/kvm && -n "${SUDO_USER:-}" ]]; then usermod -aG kvm "$SUDO_USER" || true; fi
echo "QEMU setup complete. Log out/in after group changes. Enable VT-x/AMD-V and nested virtualization in firmware/kernel settings if supported."