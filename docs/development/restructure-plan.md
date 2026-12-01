# Restructure plan (started 2026-12-01)

Goal: anyone opening `src/grandpa/` can tell what each folder does from its
name, nothing unused is left in the tree, and every file is Grandpa's own code,
so the attribution in `NOTICE` can be retired legally.

Decisions (Captain, 2026-12-01):

- Code the CLI, orb and desktop app do not use is **removed** (it stays in the
  private backup, `D:\Grandpa-backup`).
- Folders are grouped **by job**.

## Layout

```
src/grandpa/
  frontend/   cli, full-screen terminal app, orb, desktop app, phone page, voice in/out
  ai/         chat engine, planner, prompts, model runtime, engines
  backend/    Windows control, browser, files, reminders, routines, approvals
  database/   memory, notes, knowledge, profile
  core/       settings, security, events, local API, plugins, MCP
  skills/     Grandpa's own skills
```

## Where things stand

- 2026-12-01, after phase C batch 1: rewritten as Grandpa's own or removed --
  `backend/tools` (removed, its actions live in the action catalogue),
  `backend/workflow` (now `routine.py` + `runner.py`), `core/mcp` (own
  JSON-RPC client), `core/security` (now `protect.py` + `secret_store.py`),
  `ai/engine` (now `contract.py`, `finder.py`, `ollama.py`), `core/config.py`
  (now `core/settings/`), `core/types.py`, `core/events.py`,
  `ai/intelligence/model_catalog.py`, `frontend/speech` contracts and picker,
  and the CLI entry point, `init`, `config` and logging.
- Still to measure and finish: the remaining `frontend/cli` commands
  (`daemon`, `doctor`, `model`, `vault`), `frontend/speech/faster_whisper.py`,
  and any file the similarity script still flags.

## Phases

Each phase is one change: tests pass on Windows (`.venv\Scripts\python.exe -m
pytest`), `grandpa`, `grandpa chat`, `grandpa orb`, `grandpa app` and
`grandpa do` are tried by hand, then it is pushed.

| Phase | What | Status |
| --- | --- | --- |
| A1 | Remove `rust/` and `_rust_bridge.py` (never built, nothing calls it) | Done |
| A2 | Own local API (`serve`, `server`, phones, approvals) replaces the inherited one; SDK, system builder, operators, task scheduler, telemetry, traces, sessions and their commands removed | Done |
| A3 | Agents, learning router, document stores, unused tools and the manifest skill system removed; chat answers without the agent layer | Done |
| A4 | Top level, docs, README, GitHub files: own versions only | Done |
| B  | Move the remaining folders into the six groups above; update imports and tests | Done |
| C  | Rewrite the remaining inherited files that are kept (`core/`, `ai/engine/`, `core/security/`, `backend/tools/`, `frontend/cli/` commands, `frontend/speech/`) as Grandpa's own | In progress (batch 1 done) |
| D  | When no inherited file is left: update `NOTICE` and `LICENSE` (check with a lawyer first) | Planned |
| E  | Grandpa's own skills: SKILL.md guide skills next to the action skills (`grandpa skill`) | Done |

The list of inherited files is regenerated from the backup with the
script in `Claude outputs` on the development machine; it is not kept in the
repository.
