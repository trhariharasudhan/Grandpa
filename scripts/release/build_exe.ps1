<#
.SYNOPSIS
  Build dist\Grandpa\Grandpa.exe: Grandpa as a Windows application.

.DESCRIPTION
  Run from the Grandpa folder:

    powershell -ExecutionPolicy Bypass -File scripts\release\build_exe.ps1

  PyInstaller bundles Python, Grandpa and its packages into one folder,
  dist\Grandpa. Double-clicking Grandpa.exe opens the desktop app; the
  models stay in Ollama, the settings and memory in ~\.grandpa.

  Windows Smart App Control blocks programs that are not signed. Until
  Grandpa.exe is signed with a code-signing certificate it may not run on a
  PC where Smart App Control is on (the Start-menu shortcut from
  scripts\install_app_shortcut.ps1 works there today).
#>
[CmdletBinding()]
param(
  # Build a console exe (shows a terminal window, useful to see errors).
  [switch]$Console
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"

Write-Host "1/3 PyInstaller"
uv pip install --python $Python "pyinstaller>=6.10" | Out-Host

Write-Host "2/3 Building (a few minutes)"
$mode = if ($Console) { "--console" } else { "--windowed" }
& $Python -m PyInstaller --noconfirm --clean $mode `
  --name Grandpa `
  --icon "$Root\assets\brand\grandpa.ico" `
  --paths "$Root\src" `
  --collect-submodules grandpa `
  --collect-data grandpa `
  --collect-all webview `
  --exclude-module torch --exclude-module tensorflow `
  --distpath "$Root\dist" --workpath "$Root\build\pyinstaller" --specpath "$Root\build" `
  "$Root\scripts\release\grandpa_exe.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)" }

$exe = Join-Path $Root "dist\Grandpa\Grandpa.exe"
$size = "{0:N0} MB" -f ((Get-ChildItem "$Root\dist\Grandpa" -Recurse | Measure-Object Length -Sum).Sum / 1MB)
Write-Host "3/3 Done: $exe ($size)"
