# Working on Grandpa (for any coding agent)

Read by Antigravity / Gemini, Codex and other agents. Claude reads the same
rules from `.claude/skills/grandpa-dev/SKILL.md`; keep the two the same.


Grandpa is a local-first Windows AI assistant. Everything here is Captain's
own product; the goal is that every file is Grandpa's own code.

## Where things live (`src/grandpa/`)

| Folder | Job |
| --- | --- |
| `frontend/` | Everything the user touches: `cli/`, `tui/` (full-screen terminal), `app/` (desktop app), `ui/` (orb), `voice/`, `speech/`, `commands/` (`grandpa do`), `devices/` (phone) |
| `ai/` | Thinking: chat engine helpers, `planner/`, `prompt/`, `router/`, `runtime/` + `engine/` (models via Ollama), `intelligence/`, `agents/` |
| `backend/` | Doing things on the PC: `action_layer/` (catalogue, risk, executor), `desktop/`, `browser/`, `files/`, `downloads/`, `reminders.py`, `gmail/`, `calendar/`, `tools/`, `workflow/` |
| `database/` | Remembering: `core/` (memory store), `knowledge/`, `notes/`, `profile.py` |
| `core/` | Foundations: `config.py`, `types.py`, `registry.py`, `security/`, `server/` (API), `mcp/`, `plugins/`, `diagnostics/` |
| `skills/` | Grandpa's skills: `guides.py` + `library/` (SKILL.md guides), `runtime/` (action skills), `skill_builder/` |

New code goes in the folder whose job it does. A file that does two jobs is
split. Never add a new top-level module under `src/grandpa/`.

## Rules that do not bend

- Anything that changes the PC goes through `backend/action_layer`
  (catalogue entry with a risk level). Destructive or high-risk actions ask a
  plain yes/no; nothing reports "done" unless it ran.
- No secrets in code, config, logs or commits. API keys live in Windows user
  environment variables only.
- No emoji in replies, UI or docs; line icons only.
- `LICENSE` (Grandpa's proprietary licence) and `NOTICE` (open-source
  attributions, kept by law) are legal files: change them only when Captain
  asks. Never remove the OpenJarvis attribution from `NOTICE`.
- Captain's data under `~/.grandpa` is never deleted without his yes.

## Test

On the laptop (`D:\Grandpa`), always the project's own Python (Smart App
Control blocks `.venv\Scripts\grandpa.exe`):

```powershell
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\<area> --timeout=60
.venv\Scripts\python.exe -m ruff check src tests
```

Windows test runs are slow; run the folders you touched, then the wider
suite in the background and read its log. A cloud Linux sandbox lacks some
Windows-only packages, so compare failures before and after a change rather
than expecting zero there.

Try by hand after a change that touches them: `grandpa`, `grandpa chat`,
`grandpa orb`, `grandpa app`, `grandpa do open notepad`.

## Ship

- Work on `main` and push every change; Captain wants GitHub always current.
- One commit per finished step, message says what changed for the user.
- After pulling on the laptop, if `pyproject.toml` changed:
  `uv pip install -e . --no-deps --python .venv\Scripts\python.exe`.

## Talking to Captain

Simple Thanglish, honest, short. Say what works, what does not, and what is
next. Never claim a test passed that was not run.

## Before you say "done"

- Run the tests for every folder you touched and paste the last line.
- Ruff clean: `.venv\Scripts\python.exe -m ruff check src tests` and
  `ruff format --check src tests`.
- Never claim a test passed that you did not run. Never delete Captain's
  data, chats or models without his yes.
- Rust lives in `native/`; on the laptop install it with
  `scripts\install_native.ps1` (Smart App Control blocks local builds).
