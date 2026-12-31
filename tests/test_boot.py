from pathlib import Path

import backend.main as avm


def make_windows_arm_iso(path: Path) -> Path:
    descriptor = bytearray(2048)
    descriptor[1:6] = b"CD001"
    descriptor[6] = 1
    descriptor[40:72] = b"CCCOMA_A64FRE_EN-US_DV9".ljust(32, b" ")
    path.write_bytes(b"\0" * (16 * 2048) + descriptor)
    return path


def test_custom_windows_arm_iso_is_detected(tmp_path):
    iso = make_windows_arm_iso(tmp_path / "windows-arm.iso")
    profile = {
        "id": "custom", "name": "Custom image", "family": "linux",
        "arch": ["x86_64", "aarch64"], "firmware": "uefi",
        "ram_mb": 4096, "cpus": 2, "disk_gb": 40,
    }
    detected = avm.profile_for_image("custom", profile, iso)
    assert detected["family"] == "windows"
    assert detected["arch"] == ["aarch64"]
    assert detected["id"] == "windows11-arm64"


def test_non_windows_custom_iso_stays_custom(tmp_path):
    iso = tmp_path / "linux.iso"
    iso.write_bytes(b"not an iso")
    profile = {"id": "custom", "family": "linux", "arch": ["x86_64", "aarch64"]}
    assert avm.profile_for_image("custom", profile, iso) == profile


def test_windows_arm_qemu_uses_secure_uefi_usb_iso_and_nvme(tmp_path, monkeypatch):
    iso = make_windows_arm_iso(tmp_path / "windows-arm.iso")
    disk = tmp_path / "windows.qcow2"
    monkeypatch.setattr(avm, "DISKS", tmp_path)
    original_is_file = Path.is_file
    firmware_files = {
        "/usr/share/AAVMF/AAVMF_CODE.ms.fd",
        "/usr/share/AAVMF/AAVMF_VARS.ms.fd",
    }

    def fake_is_file(path):
        if str(path) in firmware_files:
            return True
        return original_is_file(path)

    def fake_copy(src, dst):
        Path(dst).write_bytes(b"vars")
        return str(dst)

    monkeypatch.setattr(Path, "is_file", fake_is_file)
    monkeypatch.setattr(avm.shutil, "copy2", fake_copy)
    vm = {
        "id": "fd82b426", "name": "windows11", "image_path": str(iso),
        "disk_path": str(disk), "cpus": 2, "memory_mb": 4096,
        "profile": {"family": "windows", "arch": ["aarch64"]},
    }
    cmd, port = avm.qemu_command(vm, {
        "architecture": "aarch64", "qemu_path": "/usr/bin/qemu-system-aarch64",
        "accelerator": "tcg",
    })
    assert port > 5700
    assert "qemu-xhci,id=usb" in cmd
    assert any(item.startswith("usb-storage,drive=installmedia") for item in cmd)
    assert any(item.startswith("nvme,drive=osdisk") for item in cmd)
    assert "-parallel" in cmd and cmd[cmd.index("-parallel") + 1] == "none"
    assert "ramfb" in cmd
    assert "usb-kbd,bus=usb.0" in cmd
    assert "usb-tablet,bus=usb.0" in cmd
    assert any("AAVMF_CODE.ms.fd" in item for item in cmd)
    assert "-cdrom" not in cmd



def test_linux_arm_qemu_uses_usb_boot_media_too(tmp_path, monkeypatch):
    iso = tmp_path / "linux-arm.iso"
    iso.write_bytes(b"linux arm installer")
    disk = tmp_path / "linux.qcow2"
    monkeypatch.setattr(avm, "DISKS", tmp_path)
    original_is_file = Path.is_file
    firmware_files = {
        "/usr/share/AAVMF/AAVMF_CODE.no-secboot.fd",
        "/usr/share/AAVMF/AAVMF_VARS.fd",
    }
    monkeypatch.setattr(Path, "is_file", lambda path: True)
    monkeypatch.setattr(avm.shutil, "copy2", lambda src, dst: Path(dst).write_bytes(b"vars"))
    vm = {
        "id": "abcd1234", "name": "linuxmint", "image_path": str(iso),
        "disk_path": str(disk), "cpus": 2, "memory_mb": 4096,
        "profile": {"family": "linux", "arch": ["aarch64"]},
    }
    cmd, _ = avm.qemu_command(vm, {
        "architecture": "aarch64", "qemu_path": "/usr/bin/qemu-system-aarch64",
        "accelerator": "tcg",
    })
    assert "qemu-xhci,id=usb" in cmd
    assert any(item.startswith("usb-storage,drive=installmedia") for item in cmd)
    assert "virtio-gpu-pci" in cmd
    assert "usb-kbd,bus=usb.0" in cmd
    assert "usb-tablet,bus=usb.0" in cmd
    assert "-cdrom" not in cmd

def iso_record(name: bytes, extent: int, size: int, flags: int = 0) -> bytes:
    length = 33 + len(name) + (1 if len(name) % 2 == 0 else 0)
    record = bytearray(length)
    record[0] = length
    record[2:6] = extent.to_bytes(4, "little")
    record[10:14] = size.to_bytes(4, "little")
    record[25] = flags
    record[28:30] = (1).to_bytes(2, "little")
    record[32] = len(name)
    record[33:33 + len(name)] = name
    return bytes(record)


def iso_directory(*records: bytes) -> bytes:
    data = b"".join(records)
    return data.ljust(2048, b"\\0")


def test_iso_boot_arch_detects_arm_and_x86_efi_loaders(tmp_path):
    for filename, loader, expected in (
        ("arm.iso", b"BOOTAA64.EFI;1", "aarch64"),
        ("x86.iso", b"BOOTX64.EFI;1", "x86_64"),
    ):
        image = bytearray(24 * 2048)
        pvd = memoryview(image)[16 * 2048:17 * 2048]
        pvd[1:6] = b"CD001"
        pvd[6] = 1
        root = iso_record(b"\\0", 20, 2048, 2)
        pvd[156:190] = root
        image[20 * 2048:21 * 2048] = iso_directory(iso_record(b"EFI", 21, 2048, 2))
        image[21 * 2048:22 * 2048] = iso_directory(iso_record(b"BOOT", 22, 2048, 2))
        image[22 * 2048:23 * 2048] = iso_directory(iso_record(loader, 23, 1024))
        path = tmp_path / filename
        path.write_bytes(image)
        assert avm.iso_boot_arch(path) == expected


def test_novnc_uses_local_scaling_not_remote_resize():
    viewer = (avm.ROOT / "frontend" / "vm.js").read_text()
    assert "rfb.scaleViewport=true" in viewer
    assert "rfb.resizeSession=false" in viewer
    assert "rfb.resizeSession=true" not in viewer
