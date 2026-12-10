# Grandpa one-line installer for Windows.
#
#   irm https://trhariharasudhan.github.io/Grandpa/install.ps1 | iex
#
# What it does, in order (nothing needs admin rights):
#   1. Checks this PC (64-bit Windows, memory, free disk) and picks the Grandpa
#      model that fits: odin-mini (lite), odin-fast (recommended) or
#      odin-brain (best). Set $env:GRANDPA_MODEL = "mini" | "fast" | "brain"
#      first to choose yourself.
#   2. Installs Ollama (the free local AI runtime) if it is missing.
#   3. Downloads the Grandpa installer from the official release, checks its
#      SHA-256, and installs Grandpa for this user: the desktop app, the
#      `grandpa` terminal command, voices and settings.
#   4. Builds the chosen Grandpa model plus the memory model in Ollama.
#
# Your settings, memory and chats live in %USERPROFILE%\.grandpa and are never
# touched by installing or reinstalling.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Release = "https://github.com/trhariharasudhan/Grandpa/releases/latest/download"

function Say($text) { Write-Host "  $text" }
function Step($n, $text) { Write-Host ""; Write-Host "[$n/4] $text" -ForegroundColor Yellow }

Write-Host ""
Write-Host "  Grandpa installer" -ForegroundColor Cyan

# --- 1. this PC ---------------------------------------------------------------
Step 1 "Checking this PC"
if (-not [Environment]::Is64BitOperatingSystem) { throw "Grandpa needs 64-bit Windows." }
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
$drive = (Get-Item $env:LOCALAPPDATA).PSDrive.Name
$freeGB = [math]::Round((Get-PSDrive $drive).Free / 1GB)
$role = $env:GRANDPA_MODEL
if (-not $role) {
  if ($ramGB -lt 12) { $role = "mini" } elseif ($ramGB -lt 24) { $role = "fast" } else { $role = "brain" }
}
$need = @{ mini = 4; fast = 8; brain = 15 }[$role]
if (-not $need) { throw "GRANDPA_MODEL must be mini, fast or brain." }
Say "Memory: $ramGB GB   Free disk on ${drive}: $freeGB GB   Model: odin-$role"
if ($freeGB -lt $need) { throw "odin-$role needs about $need GB free on ${drive}:; only $freeGB GB is free." }

# --- 2. Ollama ----------------------------------------------------------------
Step 2 "Local AI runtime (Ollama)"
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
  Say "Already installed."
} else {
  $done = $false
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    winget install --id Ollama.Ollama -e --silent --accept-package-agreements --accept-source-agreements | Out-Null
    $done = $LASTEXITCODE -eq 0
  }
  if (-not $done) {
    $setup = Join-Path $env:TEMP "OllamaSetup.exe"
    Invoke-WebRequest "https://ollama.com/download/OllamaSetup.exe" -OutFile $setup
    Start-Process $setup -ArgumentList "/SILENT" -Wait
  }
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
  if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { throw "Ollama did not install. Get it from ollama.com, then run this again." }
  Say "Installed."
}

# --- 3. Grandpa ---------------------------------------------------------------
Step 3 "Grandpa"
$setup = Join-Path $env:TEMP "Grandpa-Setup.exe"
Say "Downloading..."
Invoke-WebRequest "$Release/Grandpa-Setup.exe" -OutFile $setup
try {
  $expected = ((Invoke-WebRequest "$Release/Grandpa-Setup.exe.sha256" -UseBasicParsing).Content -split "\s+")[0].Trim().ToLower()
} catch { $expected = "" }
$actual = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
if ($expected -and $expected -ne $actual) { Remove-Item $setup; throw "The download is damaged (checksum mismatch). Run this again." }
Say "Installing..."
Start-Process $setup -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=desktopicon" -Wait
Remove-Item $setup -ErrorAction SilentlyContinue
$app = Join-Path $env:LOCALAPPDATA "Programs\Grandpa"
$cli = Join-Path $app "grandpa-cli.exe"
if (-not (Test-Path $cli)) { throw "Grandpa did not install into $app." }

# --- 4. models ----------------------------------------------------------------
Step 4 "Grandpa's AI model (odin-$role) and memory model"
Say "This downloads a few GB the first time; it can take a while."
& $cli model setup --yes --only $role --only memory
if ($LASTEXITCODE -ne 0) { Say "Model setup did not finish. Run 'grandpa model setup --yes --only $role' later." }

Write-Host ""
Write-Host "  Grandpa is ready." -ForegroundColor Green
Say "Desktop app: Start menu > Grandpa"
Say "Terminal:    open a new terminal and type  grandpa"
Write-Host ""
