# Where Everything Is

A map of the repository: what each folder is for, so you can find a thing by
its job.

## Top level

| Folder / file | What it is |
| --- | --- |
| `src/grandpa/` | **All of Grandpa's Python code.** Map below. |
| `tests/` | Automated tests. |
| `docs/` | Documentation. Map below. |
| `scripts/` | Install, setup and maintenance scripts (e.g. `install_launcher.ps1`). |
| `assets/` | Brand: logo, icons, images. |
| `configs/` | Example configuration files. |
| `models/` | Recipes for Grandpa's local models (no downloaded weights). |
| `notebooks/` | Colab/Kaggle notebooks for training Grandpa's own models. |
| `plugins/` | Example plugins (`plugins/<name>/plugin.toml`). |
| `examples/` | Small usage examples. |
| `docker/` | Container files for the home server. |
| `voice_runtime/` | Local voice models and tools (mostly downloaded, not in git). |
| `grandpa.cmd` / `grandpa.sh` | Start Grandpa without the blocked `.exe` (Windows / Linux). |
| `pyproject.toml`, `uv.lock` | Python package definition and locked versions. |
| `README.md`, `CHANGELOG.md`, `LICENSE`, `NOTICE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` | Standard project files, kept at the top where GitHub looks for them. |

Folders that only exist on your PC and are not in git: `.venv` (Python
packages), `.uv-cache`, `runtime/`, `_scratch/`, `.grandpa/`.

## `src/grandpa/`: the code, by job

Six folders, one job each. Updated 2026-12-01.

| Folder | Job | Inside |
| --- | --- | --- |
| `interface/` | Everything you see and talk to | `cli/` (every `grandpa ...` command, chat engine in `cli/chat_cmd.py`), `tui/` (full-screen terminal), `app/` (desktop app, page in `app/web/`), `ui/` (the orb, page in `ui/avatar_web/`), `voice/` + `speech/` (mic, wake word, speech in and out), `commands/` (`grandpa do`), `devices/` (paired phones), `tray.py` |
| `brain/` | Thinking and deciding | `runtime/` + `engine/` (talking to models through Ollama), `intelligence/` + `models/` (Grandpa's models), `prompt/` (how he talks), `planner/`, `router/`, `agents/`, `agent/`, `kernel/`, `coding/` |
| `actions/` | Doing things on the PC | `action_layer/` (**the one list of everything Grandpa can do**, with each action's risk), `desktop/`, `apps/`, `browser*/`, `files/`, `downloads/`, `screen/`, `vision/`, `web_search/`, `gmail/`, `calendar/`, `tools/`, `workflow/`, `projects/`, `reminders.py`, `pc_control.py`, `handlers/` (older action routes) |
| `memory/` | Remembering | `core/` (what Grandpa remembers about you), `knowledge/` (your documents), `notes/`, `profile.py`, `connectors/`, `sessions/` |
| `platform/` | Foundations | `core/` (settings, shared types, events), `security/` (safety checks, audit log), `server/` (local API), `mcp/`, `plugins/`, `diagnostics/` (`grandpa doctor`), `services/` |
| `skills/` | Grandpa's skills | `runtime/` (loading and running skills), `skill_builder/` |

Some folders inside these groups are inherited code that is being removed or
rewritten; the list and the order are in `restructure-plan.md`.

## `docs/`

| Folder | What's in it |
| --- | --- |
| `docs/user-guide/` | How to use Grandpa (e.g. `phone-access.md`). |
| `docs/getting-started/` | Install and first run. |
| `docs/product/` | Product plan, desktop app spec, MVP status. |
| `docs/architecture/` | How the code is designed. |
| `docs/audit/` | Feature inventory and known deferred issues. |
| `docs/development/` | For working on the code (this page). |
| `docs/testing/` | Test checklists. |
| `docs/release/` | Release notes and process. |
