# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# One-time setup on Windows. In PowerShell:  powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Test-Python($parts) {
  # True if this Python is 3.10+. Errors (e.g. "No suitable Python runtime found" from py.exe for a version
  # that isn't installed, or the Microsoft Store "python" stub) just mean "try the next one": Windows
  # PowerShell 5.1 would otherwise turn them into script-stopping errors.
  if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { return $false }
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $args_ = @($parts | Select-Object -Skip 1) + @("-c", "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)")
    & $parts[0] @args_ 2>&1 | Out-Null
    return ($LASTEXITCODE -eq 0)
  } catch {
    return $false
  } finally {
    $ErrorActionPreference = $old
  }
}

$py = $null
foreach ($c in @("py -3.14", "py -3.13", "py -3.12", "py -3.11", "py -3.10", "py -3", "python")) {
  $parts = $c.Split(" ")
  if (Test-Python $parts) { $py = $parts; break }
}
if (-not $py) { Write-Host "Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ (tick 'Add to PATH') and run this again."; exit 1 }
if (-not (Test-Path .venv)) { & $py[0] @($py | Select-Object -Skip 1) -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.\.venv\Scripts\python.exe -m pip install --quiet -c constraints.txt -e ".[dev]"
.\.venv\Scripts\python.exe -m playwright install chromium
New-Item -ItemType Directory -Force -Path profiles, logs | Out-Null

$scripts = (Resolve-Path .\.venv\Scripts).Path
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not ($userPath -split ";" | Where-Object { $_ -eq $scripts })) {
  $yn = Read-Host "Add the 'jh' command to your PATH so it works from any folder? [y/N]"
  if ($yn -match "^[Yy]") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$scripts", "User")
    Write-Host "Added. Open a new terminal window for it to take effect."
  }
}
Write-Host ""
& .\.venv\Scripts\jh.exe doctor
Write-Host ""
Write-Host "Done. Start with:  jh     (or .\.venv\Scripts\jh.exe)"
