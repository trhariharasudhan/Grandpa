<p align="center">
  <img src="assets/brand/grandpa-lockup.svg" alt="Grandpa" width="320">
</p>

<p align="center"><b>A personal AI assistant that lives on your Windows PC.</b><br>
Talk to it, type to it, and it does the work: opens apps, controls the PC,
reads the screen, keeps reminders and remembers what matters to you.
Everything runs locally.</p>

<p align="center"><a href="https://trhariharasudhan.github.io/Grandpa/">Website</a> ·
<a href="#quick-start">Install</a> · <a href="PRIVACY.md">Privacy</a></p>

---

## What Grandpa does

- **Talks like a friend.** English, Tamil and Thanglish. Short, casual answers,
  no help-desk lines.
- **Voice, hands-free.** Say "Hey Grandpa", or hold Ctrl+Win and speak. It
  answers out loud.
- **Controls the PC.** Apps and windows, volume and brightness, files and
  downloads, the browser, keyboard and mouse, power.
- **Sees the screen.** Reads what is on screen (OCR) and finds buttons and
  fields to act on.
- **Remembers.** Reminders that fire on time, notes, and long-term memory you
  control.
- **Asks before anything risky.** Closing apps, deleting, shutting down or
  sending a message gets a plain yes/no first, and Grandpa never says
  "done" unless it really ran.
- **Stays private.** The model runs on your PC through Ollama. Your data stays
  in `~/.grandpa`.

## Four ways in

| Command | What you get |
| --- | --- |
| `grandpa` | Full-screen chat in the terminal, with themes, `@files` and voice. |
| `grandpa orb` | A small ring on the desktop. Say "Hey Grandpa" and talk. |
| `grandpa app` | A desktop chat window with settings and history. |
| `grandpa do open notepad` | One command, done, back to work. |

All four share one brain, so they answer the same way.

Keys (left hand, from any app): **Ctrl+Alt+A** turns the orb on and off,
**Ctrl+Alt+Q** opens the chat, hold **Ctrl+Win** to talk.

## Quick start

```powershell
git clone https://github.com/trhariharasudhan/Grandpa.git D:\Grandpa
cd D:\Grandpa
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
grandpa doctor
grandpa
```

You need Windows 11, [Ollama](https://ollama.com/), Git and
[uv](https://docs.astral.sh/uv/). Details: [Install](docs/getting-started/installation.md).

## Things to try

```text
open notepad
volume down
what's the weather in Salem
remind me in 20 minutes to drink water
what's on my screen
today's headlines
close chrome            (asks first)
```

## How it is built

```mermaid
flowchart TD
  You(["You"]) --> Ways["Terminal chat - Orb - Desktop app - Voice - Phone"]
  Ways --> Brain["Brain: understands you, answers with a local model (Ollama)"]
  Brain --> Actions["Action list: every PC action with its risk level"]
  Actions -->|risky| Ask["Asks you yes / no first"]
  Ask --> Do["Does it: Windows, apps, browser, files, reminders, Gmail, Calendar"]
  Actions -->|safe| Do
  Brain <--> Memory["Memory and notes (on this PC only)"]
  Routines["Routines (YAML) and skills"] --> Actions
```

Main parts and where they live (all under `src/grandpa/`):

| Part | What it does | Where |
| --- | --- | --- |
| Terminal chat | `grandpa`, `grandpa chat` | `frontend/tui/`, `frontend/cli/chat_cmd.py` |
| Orb | Ring on the desktop, hold Ctrl+Win to talk | `frontend/ui/`, `frontend/cli/avatar_cmd.py` |
| Desktop app | Chat window | `frontend/app/` |
| Voice | Wake word, speech in and out | `frontend/voice/`, `frontend/speech/` |
| Phone | Phone page and paired devices | `frontend/app/phone.py`, `core/server/` |
| Brain | Understands, plans, answers | `ai/core_ai_brain.py`, `frontend/cli/_tool_loop.py`, `ai/planner/` |
| Model runtime | Talks to Ollama or a GGUF file | `ai/runtime/`, `ai/engine/` |
| Action list | Every action Grandpa may run, with its risk | `backend/action_layer/catalogue.py` |
| Action runner | Checks risk, asks you, runs, logs | `backend/action_layer/executor.py`, `backend/approvals.py` |
| PC control | Windows, apps, screen, browser, files | `backend/` |
| Reminders | Reminders and scheduled tasks | `backend/reminders.py`, `backend/task_scheduler.py` |
| Routines | Step lists in YAML | `backend/workflow/routine.py`, `runner.py` |
| Memory | What Grandpa remembers about you | `database/core/`, `database/memory_context.py` |
| Notes and knowledge | Your notes and documents | `database/notes/`, `database/knowledge/` |
| Skills | Guide skills and action skills | `skills/` |
| Settings | `~/.grandpa/config.toml` | `core/settings/` |
| Local API, plugins, MCP | Other apps and devices talking to Grandpa | `core/server/`, `core/plugins/`, `core/mcp/` |
| Security | Encrypted keys, private folders | `core/security/` |

More: [How Grandpa is built](docs/architecture/overview.md) and
[Where everything is](docs/development/repo-structure.md).

## Docs

- [Install](docs/getting-started/installation.md) and [Settings](docs/getting-started/configuration.md)
- [Everyday use](docs/user-guide/everyday-use.md): reminders, voice, automation, fixing problems
- [Terminal interface](docs/user-guide/terminal-interface.md), [Wake word](docs/user-guide/wake-word.md), [Phone access](docs/user-guide/phone-access.md)
- [Security](docs/architecture/security.md), [Privacy](PRIVACY.md), [Code signing](CODE_SIGNING.md)
- [Product plan](docs/product/PRODUCT-PLAN.md)

## Status

Grandpa is in active development by Hari Hara Sudhan. The chat, the orb,
voice, Windows control and reminders work daily; Grandpa's own models and
voice are being trained.

## License

Grandpa is proprietary software by Hari Hara Sudhan (Trident); see
[LICENSE](LICENSE). Open-source parts it uses keep their own licences, listed
in [NOTICE](NOTICE) with their texts in [licenses/](licenses/).
