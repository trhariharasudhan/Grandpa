# Install Grandpa

## You need

- Windows 11 (Windows 10 works for most things)
- [Ollama](https://ollama.com/) for the local model
- Git and [uv](https://docs.astral.sh/uv/)
- A microphone for voice (optional)

## One command

```powershell
git clone https://github.com/trhariharasudhan/Grandpa.git D:\Grandpa
cd D:\Grandpa
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

The installer sets up Python and the packages, checks Ollama, adds the
`grandpa` command, runs the first-run wizard and ends with `grandpa doctor`.
It is safe to run again; `-DryRun` shows the steps without doing them.

## Use it

```powershell
grandpa          # full-screen chat in the terminal
grandpa orb      # the ring: say "Hey Grandpa"
grandpa app      # the desktop window
grandpa do open notepad
grandpa doctor   # what works, and the exact fix for what does not
```

If Windows says an Application Control policy blocked `grandpa.exe`, run
`scripts\install_launcher.ps1` once and open a new terminal; see
[Launcher](launcher.md).

## Update

```powershell
cd D:\Grandpa
git pull
uv sync --extra server --extra voice --extra screen
```
