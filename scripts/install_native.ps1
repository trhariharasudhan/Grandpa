<#
.SYNOPSIS
  Install Grandpa's Rust module (grandpa-native) from the latest CI build.

.DESCRIPTION
  Run from the Grandpa folder:

    powershell -ExecutionPolicy Bypass -File scripts\install_native.ps1

  GitHub builds the module on Windows for every change under native/
  (.github/workflows/native.yml). This downloads that wheel with the
  GitHub CLI (gh, signed in) and installs it into .venv.

  Why not build it here: with Smart App Control on, cargo cannot run the
  small build programs it compiles for each crate ("An Application Control
  policy has blocked this file"), even with Visual Studio Build Tools
  installed. The finished module loads fine.

  Without it Grandpa still works: the same functions run in Python.
#>
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$run = gh run list --workflow native.yml --status success --limit 1 --json databaseId --jq ".[0].databaseId"
if (-not $run) { throw "No successful Rust build on GitHub yet." }
$folder = Join-Path $Root "native\ci-wheel"
if (Test-Path $folder) { Remove-Item -Recurse -Force $folder }
gh run download $run -n grandpa-native-windows-latest -D $folder
$wheel = Get-ChildItem "$folder\*.whl" | Select-Object -First 1
uv pip install --python $Python --reinstall $wheel.FullName
& $Python -c "from grandpa.core import native; print(native.status())"
