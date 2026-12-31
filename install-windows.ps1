$ErrorActionPreference = "Stop"
$api = "https://api.github.com/repos/git123hub496/WM-Web-Machine-/releases/latest"
$release = Invoke-RestMethod -Uri $api
$asset = $release.assets | Where-Object { $_.name -like "*setup*.exe" -or $_.name -like "*win*.exe" } | Select-Object -First 1
if (-not $asset) { throw "No AVM Windows installer found. A v* release tag must be built first." }
$target = Join-Path $env:TEMP "AVM-Setup.exe"
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $target
Start-Process -FilePath $target -Wait
