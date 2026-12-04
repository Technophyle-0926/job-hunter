# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# Install or update Job Hunter on Windows. In PowerShell:
#   irm https://raw.githubusercontent.com/Technophyle-0926/job-hunter/main/install.ps1 | iex
# Installs into %USERPROFILE%\JobHunter (set $env:JH_DIR to choose another folder). Your profiles are never touched.
function Install-JobHunter {
  $ErrorActionPreference = "Stop"
  $Repo = if ($env:JH_REPO) { $env:JH_REPO } else { "https://github.com/Technophyle-0926/job-hunter.git" }
  $Dir = if ($env:JH_DIR) { $env:JH_DIR } else { Join-Path $env:USERPROFILE "JobHunter" }
  Write-Host "Job Hunter installer - (c) 2026 Meet Vishavadia - personal use only (see LICENSE)"

  function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
  function HasPython {
    foreach ($c in @(@("py", "-3"), @("python"))) {
      if (Have $c[0]) {
        & $c[0] @($c | Select-Object -Skip 1) -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $true }
      }
    }
    return $false
  }
  function Offer($name, $id, $manual) {
    if (Have "winget") {
      $yn = Read-Host "$name is needed. Install it now with winget? [y/N]"
      if ($yn -match "^[Yy]") {
        winget install --id $id -e --source winget --accept-package-agreements --accept-source-agreements
        Write-Host "Installed. Close this window, open a new PowerShell window and run the install command again."
        return $false
      }
    }
    Write-Host "$name is needed: $manual  Then run the install command again."
    return $false
  }

  if (-not (Have "git")) { if (-not (Offer "Git" "Git.Git" "https://git-scm.com/download/win")) { return } }
  if (-not (HasPython)) {
    if (-not (Offer "Python 3.12" "Python.Python.3.12" "https://www.python.org/downloads/ (tick 'Add python.exe to PATH').")) { return }
  }
  if (Test-Path (Join-Path $Dir ".git")) {
    Write-Host "Updating $Dir"
    git -C $Dir pull --ff-only --quiet
  } elseif (Test-Path $Dir) {
    Write-Host "$Dir already exists and isn't a Job Hunter install. Choose another folder: `$env:JH_DIR = 'C:\path'"
    return
  } else {
    Write-Host "Downloading into $Dir"
    git clone --quiet $Repo $Dir
  }
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dir "setup.ps1")
}
Install-JobHunter
