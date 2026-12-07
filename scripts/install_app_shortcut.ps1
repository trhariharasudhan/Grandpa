<#
.SYNOPSIS
  Put Grandpa in the Start menu and on the desktop, and give the orb its key.

.DESCRIPTION
  Run from the Grandpa folder:

    powershell -ExecutionPolicy Bypass -File scripts\install_app_shortcut.ps1

  Makes:
    - "Grandpa" (Start menu and desktop): opens the app window.
    - "Grandpa Orb" (Start menu) with the key Ctrl+Alt+A: turns the orb on,
      and the same key turns it off again (grandpa.frontend.ui.orb_toggle).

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
  @{ Path = (Join-Path $desktop "Grandpa.lnk"); Args = "-m grandpa app"; Key = ""; Note = "Grandpa, your local AI assistant" },
  @{ Path = (Join-Path $programs "Grandpa Orb.lnk"); Args = "-m grandpa.frontend.ui.orb_toggle"; Key = "CTRL+ALT+A"; Note = "Turn Grandpa's orb on or off (Ctrl+Alt+A)" }
)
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
  if ($s.Key) { $shortcut.Hotkey = $s.Key }
  $shortcut.Save()
  if ($s.Key) { "Made $($s.Path) (key: $($s.Key))" } else { "Made $($s.Path)" }
}
