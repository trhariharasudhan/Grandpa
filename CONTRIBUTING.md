# Working on Grandpa

Grandpa is a personal project. Issues and ideas are welcome; pull requests
are read, but the direction is set by the maintainer.

## Set up (Windows 11)

```powershell
git clone https://github.com/trhariharasudhan/Grandpa.git
cd Grandpa
uv sync --extra dev --extra server --extra voice --extra screen
.\scripts\install_launcher.ps1
grandpa doctor
```

## Before a change goes in

- Code lives in the folder whose job it does; see
  `docs/development/repo-structure.md`.
- Anything that changes the PC goes through the action layer with a risk
  level, and asks a plain yes/no when it can do damage.
- `uv run ruff check src tests` is clean and the tests for what changed pass
  on Windows (`.venv\Scripts\python.exe -m pytest <tests>`).
- No secrets in code, config, logs or commits.
