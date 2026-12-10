<#
.SYNOPSIS
  Build dist\installer\Grandpa-Setup-<version>.exe with Inno Setup 6.
.DESCRIPTION
  Builds dist\Grandpa first (build_exe.ps1) unless -SkipExe is given, then
  runs Inno Setup's compiler on scripts\release\grandpa_installer.iss.
  Inno Setup is free: winget install JRSoftware.InnoSetup
#>
[CmdletBinding()]
param([switch]$SkipExe)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")

$iscc = @(
  (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
  "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
  "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) {
  Write-Error "Inno Setup 6 is not installed. Install it with: winget install JRSoftware.InnoSetup"
}

if (-not $SkipExe) { & (Join-Path $PSScriptRoot "build_exe.ps1") }
if (-not (Test-Path (Join-Path $Root "dist\Grandpa\Grandpa.exe"))) {
  Write-Error "dist\Grandpa\Grandpa.exe is missing. Run scripts\release\build_exe.ps1 first."
}

$version = (Select-String -Path (Join-Path $Root "pyproject.toml") -Pattern '^version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
& $iscc "/DAppVersion=$version" (Join-Path $PSScriptRoot "grandpa_installer.iss")
if ($LASTEXITCODE -ne 0) { Write-Error "Inno Setup failed ($LASTEXITCODE)." }
$out = Join-Path $Root "dist\installer\Grandpa-Setup-$version.exe"
# Stable names for the release page, used by site/install.ps1.
$stable = Join-Path $Root "dist\installer\Grandpa-Setup.exe"
Copy-Item $out $stable -Force
(Get-FileHash $stable -Algorithm SHA256).Hash.ToLower() + "  Grandpa-Setup.exe" | Set-Content "$stable.sha256" -Encoding ASCII
Write-Host "Installer: $out ($('{0:N0} MB' -f ((Get-Item $out).Length / 1MB)))"
Write-Host "For the release: $stable and $stable.sha256"
