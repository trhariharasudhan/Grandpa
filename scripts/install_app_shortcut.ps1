<#
.SYNOPSIS
  Put "Grandpa" in the Start menu and on the desktop, opening the app window.

.DESCRIPTION
  Run from the Grandpa folder:

    powershell -ExecutionPolicy Bypass -File scripts\install_app_shortcut.ps1

  The shortcut starts the project's own pythonw.exe (no terminal window) with
  `-m grandpa app`, and carries Grandpa's icon, so Grandpa opens like any
  installed program and can be pinned to the taskbar. No new .exe is made,
  so Smart App Control has nothing to block. -Remove takes both away.
#>
[CmdletBinding()]
param([switch]$Remove)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..").Path
$places = @(
  (Join-Path ([Environment]::GetFolderPath("Programs")) "Grandpa.lnk"),
  (Join-Path ([Environment]::GetFolderPath("Desktop")) "Grandpa.lnk")
)
if ($Remove) {
  foreach ($lnk in $places) { if (Test-Path $lnk) { Remove-Item $lnk; "Removed $lnk" } }
  return
}
$pythonw = Join-Path $Root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Not found: $pythonw. Run scripts\install.ps1 first." }
$shell = New-Object -ComObject WScript.Shell
foreach ($lnk in $places) {
  $shortcut = $shell.CreateShortcut($lnk)
  $shortcut.TargetPath = $pythonw
  $shortcut.Arguments = "-m grandpa app"
  $shortcut.WorkingDirectory = $Root
  $shortcut.IconLocation = "$Root\assets\brand\grandpa.ico,0"
  $shortcut.Description = "Grandpa, your local AI assistant"
  $shortcut.Save()
  "Made $lnk"
}
