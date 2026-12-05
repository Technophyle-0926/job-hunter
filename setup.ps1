# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# One-time setup on Windows. In PowerShell:  powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Test-Python($parts) {
  # True if this Python is 3.11+. Errors (e.g. "No suitable Python runtime found" from py.exe for a version
  # that isn't installed, or the Microsoft Store "python" stub) just mean "try the next one": Windows
  # PowerShell 5.1 would otherwise turn them into script-stopping errors.
  if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { return $false }
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $args_ = @($parts | Select-Object -Skip 1) + @("-c", "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)")
    & $parts[0] @args_ 2>&1 | Out-Null
    return ($LASTEXITCODE -eq 0)
  } catch {
    return $false
  } finally {
    $ErrorActionPreference = $old
  }
}

$py = $null
foreach ($c in @("py -3.14", "py -3.13", "py -3.12", "py -3.11", "py -3", "python")) {
  $parts = $c.Split(" ")
  if (Test-Python $parts) { $py = $parts; break }
}
function Stop-Setup($msg) { Write-Host ""; Write-Host "Setup stopped: $msg"; exit 1 }

if (-not $py) {
  Write-Host "Python 3.11 or newer is needed (3.12 recommended)."
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    $yn = Read-Host "Install Python 3.12 now with winget? [y/N]"
    if ($yn -match "^[Yy]") {
      winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
      Write-Host "Installed. Close this window, open a new PowerShell window and run the install command again."
      exit 0
    }
  }
  Stop-Setup "install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again."
}
Write-Host "Using Python: $($py -join ' ')"
# A .venv made by an older or missing Python (e.g. an earlier failed setup) is rebuilt.
if ((Test-Path .venv) -and -not (Test-Python @(".\.venv\Scripts\python.exe"))) {
  Write-Host "Rebuilding the .venv folder (it was made with an older Python)."
  Remove-Item -Recurse -Force .venv
}
if (-not (Test-Path .venv)) {
  & $py[0] @($py | Select-Object -Skip 1) -m venv .venv
  if ($LASTEXITCODE -ne 0) { Stop-Setup "couldn't create the .venv folder." }
}
.\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.\.venv\Scripts\python.exe -m pip install --quiet -c constraints.txt -e ".[dev]"
if ($LASTEXITCODE -ne 0) { Stop-Setup "installing the Python packages failed (see the messages above). Check your internet connection and run this again." }
.\.venv\Scripts\python.exe -m playwright install chromium
if ($LASTEXITCODE -ne 0) { Stop-Setup "downloading the browser (Chromium) failed. Check your internet connection and run this again." }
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
