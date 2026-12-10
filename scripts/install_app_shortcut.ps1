<#
.SYNOPSIS
  Put Grandpa in the Start menu and on the desktop, and give the orb its key.

.DESCRIPTION
  Run from the Grandpa folder:

    powershell -ExecutionPolicy Bypass -File scripts\install_app_shortcut.ps1

  Makes:
    - "Grandpa" (Start menu and desktop): opens the app window.
    The orb has no Start-menu entry: Ctrl+Alt+A or the app opens it.
    - Starts the Ctrl+Alt+A listener (grandpa.frontend.ui.orb_hotkey), which
      also starts at sign-in: the same key turns the orb on and off.

  Both start the project's own pythonw.exe (no terminal window) and carry
  Grandpa's icon. No new .exe is made, so Smart App Control has nothing to
  block. Windows only reacts to a shortcut's key when the shortcut is in the
  Start menu or on the desktop, which is why the orb one lives there.
  -Remove takes them all away.
#>
[CmdletBinding()]
param([switch]$Remove)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..").Path
$programs = [Environment]::GetFolderPath("Programs")
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcuts = @(
  @{ Path = (Join-Path $programs "Grandpa.lnk"); Args = "-m grandpa app"; Key = ""; Note = "Grandpa, your local AI assistant" },
  @{ Path = (Join-Path $desktop "Grandpa.lnk"); Args = "-m grandpa app"; Key = ""; Note = "Grandpa, your local AI assistant" }
)
# Older versions made a separate "Grandpa Orb" entry; it is not wanted.
$oldOrb = Join-Path $programs "Grandpa Orb.lnk"
if (Test-Path $oldOrb) { Remove-Item $oldOrb; "Removed $oldOrb" }
if ($Remove) {
  foreach ($s in $shortcuts) { if (Test-Path $s.Path) { Remove-Item $s.Path; "Removed $($s.Path)" } }
  return
}
$pythonw = Join-Path $Root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Not found: $pythonw. Run scripts\install.ps1 first." }
$shell = New-Object -ComObject WScript.Shell
foreach ($s in $shortcuts) {
  $shortcut = $shell.CreateShortcut($s.Path)
  $shortcut.TargetPath = $pythonw
  $shortcut.Arguments = $s.Args
  $shortcut.WorkingDirectory = $Root
  $shortcut.IconLocation = "$Root\assets\brand\grandpa.ico,0"
  $shortcut.Description = $s.Note
  # No shortcut key: the listener owns Ctrl+Alt+A (a shortcut's key could
  # stop working until the shortcut was saved again).
  $shortcut.Hotkey = ""
  $shortcut.Save()
  "Made $($s.Path)"
}
Start-Process -FilePath $pythonw -ArgumentList "-m", "grandpa.frontend.ui.orb_hotkey" -WorkingDirectory $Root
"Orb key ready: Ctrl+Alt+A turns the orb on and off"
