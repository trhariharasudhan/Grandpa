# Grandpa one-line installer for Windows.
#
#   irm https://trhariharasudhan.github.io/Grandpa/install.ps1 | iex
#
# What it does, in order (nothing needs admin rights):
#   1. Checks this PC (64-bit Windows, memory, free disk), checks that a
#      Grandpa release is published, and picks the model that fits:
#      odin-mini (lite), odin-fast (recommended) or odin-brain (best).
#      Set $env:GRANDPA_MODEL = "mini" | "fast" | "brain" first to choose.
#   2. Installs Ollama (the free local AI runtime) if it is missing.
#   3. Downloads the Grandpa installer, checks its SHA-256, and installs
#      Grandpa for this user: the desktop app and the `grandpa` command.
#   4. Builds the chosen Grandpa model plus the memory model in Ollama.
#   5. Downloads the offline voices (English and Tamil).
#
# Nothing is changed on this PC until step 1 has passed. Your settings, memory
# and chats live in %USERPROFILE%\.grandpa and are never touched by installing
# or reinstalling.

function Install-Grandpa {
  $ErrorActionPreference = "Stop"
  $ProgressPreference = "SilentlyContinue"
  # Windows PowerShell 5.1 still defaults to old TLS; GitHub needs 1.2.
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

  $Release = $env:GRANDPA_RELEASE_URL
  if (-not $Release) { $Release = "https://github.com/trhariharasudhan/Grandpa/releases/latest/download" }
  $Release = $Release.TrimEnd("/")

  function Say($text) { Write-Host "  $text" }
  function Step($n, $text) { Write-Host ""; Write-Host "[$n/5] $text" -ForegroundColor Yellow }
  function Stop-Install($text) { Write-Host ""; Write-Host "  $text" -ForegroundColor Red; Write-Host "" }
  function Get-Text($url) {
    for ($i = 1; $i -le 3; $i++) {
      try { return (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 30).Content } catch {
        $code = $null
        if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        if ($code -eq 404) { return $null }
        if ($i -eq 3) { throw }
        Start-Sleep -Seconds (2 * $i)
      }
    }
  }

  Write-Host ""
  Write-Host "  Grandpa installer" -ForegroundColor Cyan

  # --- 1. this PC and the release ---------------------------------------------
  Step 1 "Checking this PC"
  if (-not [Environment]::Is64BitOperatingSystem) { Stop-Install "Grandpa needs 64-bit Windows."; return }
  $ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
  $drive = (Get-Item $env:LOCALAPPDATA).PSDrive.Name
  $freeGB = [math]::Round((Get-PSDrive $drive).Free / 1GB)
  $role = $env:GRANDPA_MODEL
  if (-not $role) {
    if ($ramGB -lt 12) { $role = "mini" } elseif ($ramGB -lt 24) { $role = "fast" } else { $role = "brain" }
  }
  $need = @{ mini = 4; fast = 8; brain = 15 }[$role]
  if (-not $need) { Stop-Install "GRANDPA_MODEL must be mini, fast or brain."; return }
  Say "Memory: $ramGB GB   Free disk on ${drive}: $freeGB GB   Model: odin-$role"
  if ($freeGB -lt $need) { Stop-Install "odin-$role needs about $need GB free on ${drive}:, and only $freeGB GB is free. Free up space and run this again."; return }

  try { $sum = Get-Text "$Release/Grandpa-Setup.exe.sha256" } catch {
    Stop-Install "Could not reach the Grandpa download server. Check the internet connection and run this again."; return
  }
  if (-not $sum) {
    Stop-Install "Grandpa is not released yet, so there is nothing to install. Nothing was changed on this PC."
    Say "Watch the website for the first release."
    Write-Host ""
    return
  }
  $expected = ($sum.Trim() -split "\s+")[0].ToLower()
  if ($expected -notmatch "^[0-9a-f]{64}$") { Stop-Install "The release checksum looks wrong. Nothing was changed on this PC."; return }
  Say "Release found."

  # --- 2. Ollama --------------------------------------------------------------
  Step 2 "Odin Engine (runs Grandpa's AI models)"
  if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Say "Already installed."
  } else {
    $done = $false
    if (Get-Command winget -ErrorAction SilentlyContinue) {
      winget install --id Ollama.Ollama -e --silent --accept-package-agreements --accept-source-agreements | Out-Null
      $done = $LASTEXITCODE -eq 0
    }
    if (-not $done) {
      $ollamaSetup = Join-Path $env:TEMP "OllamaSetup.exe"
      Invoke-WebRequest "https://ollama.com/download/OllamaSetup.exe" -OutFile $ollamaSetup -UseBasicParsing
      $sig = Get-AuthenticodeSignature $ollamaSetup
      if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "Ollama") {
        Remove-Item $ollamaSetup -ErrorAction SilentlyContinue
        Stop-Install "The Odin Engine download is not signed by its maker, so it was not run. Try again later."; return
      }
      # WaitForExit waits for the setup only, not for the engine it starts
      (Start-Process $ollamaSetup -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -PassThru).WaitForExit()
      Remove-Item $ollamaSetup -ErrorAction SilentlyContinue
    }
    # Run the engine hidden: close its own window and keep it out of start-up
    # (Grandpa starts the engine itself, without a window, when it needs it).
    Get-Process "ollama app" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "Ollama.lnk") -ErrorAction SilentlyContinue
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
    if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { Stop-Install "The Odin Engine did not install. Check the internet connection and run this again."; return }
    Say "Installed."
  }

  # --- 3. Grandpa -------------------------------------------------------------
  Step 3 "Grandpa"
  $setup = Join-Path $env:TEMP "Grandpa-Setup.exe"
  Say "Downloading..."
  $got = $false
  for ($i = 1; $i -le 3 -and -not $got; $i++) {
    try { Invoke-WebRequest "$Release/Grandpa-Setup.exe" -OutFile $setup -UseBasicParsing; $got = $true }
    catch { if ($i -lt 3) { Say "Download interrupted, trying again..."; Start-Sleep -Seconds (3 * $i) } }
  }
  if (-not $got) { Stop-Install "The download kept failing. Check the internet connection and run this again."; return }
  $actual = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
  if ($expected -ne $actual) { Remove-Item $setup -ErrorAction SilentlyContinue; Stop-Install "The download is damaged (checksum mismatch). Run this again."; return }
  Say "Installing..."
  (Start-Process $setup -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/TASKS=desktopicon" -PassThru).WaitForExit()
  Remove-Item $setup -ErrorAction SilentlyContinue
  $app = Join-Path $env:LOCALAPPDATA "Programs\Grandpa"
  $cli = Join-Path $app "grandpa-cli.exe"
  if (-not (Test-Path $cli)) { Stop-Install "Grandpa did not install into $app."; return }

  # --- 4. models --------------------------------------------------------------
  Step 4 "Grandpa's AI model (odin-$role) and memory model"
  Say "This downloads a few GB the first time; it can take a while."
  $engine = (Get-Command ollama -ErrorAction SilentlyContinue).Source
  if ($engine) {
    try { Invoke-WebRequest "http://127.0.0.1:11434/api/tags" -UseBasicParsing -TimeoutSec 2 | Out-Null }
    catch { Start-Process $engine -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep -Seconds 5 }
  }
  & $cli model setup --yes --only $role --only memory
  if ($LASTEXITCODE -ne 0) { Say "Model setup did not finish. Run 'grandpa model setup --yes --only $role' later." }

  # --- 5. voices --------------------------------------------------------------
  Step 5 "Grandpa's offline voices (English and Tamil)"
  Say "About 175 MB. Speech recognition downloads itself the first time you use the mic."
  & $cli setup --yes --skip-models --no-doctor
  if ($LASTEXITCODE -ne 0) { Say "Voice setup did not finish. Run 'grandpa setup --yes --skip-models' later." }

  Write-Host ""
  Write-Host "  Grandpa is ready." -ForegroundColor Green
  Say "Desktop app: Start menu > Grandpa"
  Say "Terminal:    open a new terminal and type  grandpa"
  Write-Host ""
}

Install-Grandpa
