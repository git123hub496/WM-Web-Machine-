$ErrorActionPreference = "Stop"
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "winget is required. Install App Installer from Microsoft Store." }
winget install --id SoftwareFreedomConservancy.QEMU -e --accept-package-agreements --accept-source-agreements
Write-Host "QEMU setup attempted. Ensure Windows Hypervisor Platform is enabled in Windows Features and firmware virtualization is enabled."
Write-Host "Optional Windows features may require administrator rights and a reboot; this script does not change them automatically."