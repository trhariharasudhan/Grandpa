# Restructure plan (started 2026-12-01)

Goal: anyone opening `src/grandpa/` can tell what each folder does from its
name, nothing unused is left in the tree, and every file is Grandpa's own code,
so the attribution in `NOTICE` can be retired legally.

Decisions (Captain, 2026-12-01):

- Code the CLI, orb and desktop app do not use is **removed** (it stays in the
  private backup, `D:\Grandpa-backup`).
- Folders are grouped **by job**.

## Target layout

```
src/grandpa/
  interface/   cli, full-screen terminal app, orb, desktop app, phone page, voice in/out
  brain/       chat engine, planner, prompts, model runtime
  actions/     Windows control, browser, files, downloads, reminders, gmail, calendar
  memory/      memory, notes, knowledge, profile, databases
  platform/    config, security, logs, paths, settings
  skills/      Grandpa's own skills
```

## Where things stand

- 670 Python files under `src/grandpa/` (2026-12-01, after A2).
- 153 of them are still inherited and need a rewrite or removal.
  Some are heavily rewritten (`cli/chat_cmd.py`), some are untouched inherited platform
  code (`mcp/`, `server/`, `sdk.py`, `workflow/`, `learning/`, `telemetry/`).
- The chat path still imports `mcp`, `agents`, `engine`, `security` and
  `core`, so these cannot simply be deleted; they are untangled one at a time.

## Phases

Each phase is one change: tests pass on Windows (`.venv\Scripts\python.exe -m
pytest`), `grandpa`, `grandpa chat`, `grandpa orb`, `grandpa app` and
`grandpa do` are tried by hand, then it is pushed.

| Phase | What | Status |
| --- | --- | --- |
| A1 | Remove `rust/` and `_rust_bridge.py` (never built, nothing calls it) | Done |
| A2 | Own local API (`serve`, `server`, phones, approvals) replaces the inherited one; SDK, system builder, operators, task scheduler, telemetry, traces, sessions and their commands removed | Done |
| A3 | Untangle the chat path from `mcp`, `agents`, `learning`, then remove what is left unused | Next |
| A4 | Top level, docs, README, GitHub files: own versions only | Done |
| B  | Move the remaining folders into the six groups above; update imports and tests | Done |
| C  | Rewrite the remaining inherited files that are kept (`platform/core/`, `brain/engine/`, `platform/security/`, `actions/tools/`, `interface/cli/` commands, `interface/speech/`) as Grandpa's own | Planned |
| D  | When no inherited file is left: update `NOTICE` and `LICENSE` (check with a lawyer first) | Planned |
| E  | Grandpa's own skills: one format that Grandpa runs and that also guides development work | Planned |

The list of inherited files is regenerated from the backup with the
script in `Claude outputs` on the development machine; it is not kept in the
repository.
