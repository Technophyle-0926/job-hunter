# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
# Install or update Job Hunter on Windows. In PowerShell:
#   irm https://raw.githubusercontent.com/Technophyle-0926/job-hunter/main/install.ps1 | iex
# Installs into %USERPROFILE%\JobHunter (set $env:JH_DIR to choose another folder). Your profiles are never touched.
function Install-JobHunter {
  $ErrorActionPreference = "Stop"
  $Slug = if ($env:JH_SLUG) { $env:JH_SLUG } else { "Technophyle-0926/job-hunter" }
  $Repo = if ($env:JH_REPO) { $env:JH_REPO } else { "https://github.com/$Slug.git" }
  $Dir = if ($env:JH_DIR) { $env:JH_DIR } else { Join-Path $env:USERPROFILE "JobHunter" }
  Write-Host "Job Hunter installer - (c) 2026 Meet Vishavadia - personal use only (see LICENSE)"

  function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
  function HasPython {
    # Errors from py.exe / the Store "python" stub mean "not found", not "stop the installer".
    foreach ($c in @(@("py", "-3"), @("python"))) {
      if (Have $c[0]) {
        $old = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
          & $c[0] @($c | Select-Object -Skip 1) -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>&1 | Out-Null
          if ($LASTEXITCODE -eq 0) { return $true }
        } catch {
        } finally {
          $ErrorActionPreference = $old
        }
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
    Write-Host "Python 3.11 or newer wasn't found (an older Python doesn't count)."
    if (-not (Offer "Python 3.12" "Python.Python.3.12" "https://www.python.org/downloads/ (tick 'Add python.exe to PATH').")) { return }
  }
  if ((Test-Path $Dir) -and -not (Test-Path (Join-Path $Dir ".git"))) {
    Write-Host "$Dir already exists and isn't a Job Hunter install. Choose another folder: `$env:JH_DIR = 'C:\path'"
    return
  }
  function Get-Code {   # download or update without asking for a password
    $env:GIT_TERMINAL_PROMPT = "0"
    if (Test-Path (Join-Path $Dir ".git")) { git -C $Dir pull --ff-only --quiet | Out-Host } else { git clone --quiet $Repo $Dir | Out-Host }
    $ok = ($LASTEXITCODE -eq 0)
    Remove-Item Env:GIT_TERMINAL_PROMPT -ErrorAction SilentlyContinue
    return $ok
  }
  if (Test-Path (Join-Path $Dir ".git")) { Write-Host "Updating $Dir" } else { Write-Host "Downloading into $Dir" }
  if (-not (Get-Code)) {
    # Normally no sign-in is needed. If the repository is private again, sign in with the GitHub CLI.
    if (-not $env:JH_REPO -and (Have "gh")) {
      Write-Host "Signing in to GitHub..."
      $old = $ErrorActionPreference
      $ErrorActionPreference = "Continue"
      try { gh auth status 2>&1 | Out-Null; $signedIn = ($LASTEXITCODE -eq 0) } catch { $signedIn = $false }
      finally { $ErrorActionPreference = $old }
      if (-not $signedIn) { gh auth login --hostname github.com --git-protocol https --web }
      gh auth setup-git --hostname github.com
      if (-not (Get-Code)) { Write-Host "Couldn't download $Slug. Check your access and internet connection."; return }
    } else {
      Write-Host "Couldn't download $Slug. Check your internet connection and try again."
      return
    }
  }
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Dir "setup.ps1")
}
Install-JobHunter
