<p align="center">
  <img src="assets/brand/grandpa-lockup.svg" alt="Grandpa" width="320">
</p>

<p align="center"><b>A personal AI assistant that lives on your Windows PC.</b><br>
Talk to it, type to it, and it does the work: opens apps, controls the PC,
reads the screen, keeps reminders and remembers what matters to you.
Everything runs locally.</p>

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
flowchart LR
  In["Chat, orb, app, voice, phone"] --> Brain["Brain<br/>local model via Ollama"]
  In --> Quick["Quick routes"]
  Brain --> Layer["Action layer<br/>risk level per action"]
  Quick --> Layer
  Layer -->|risky| Ask["Plain yes/no"]
  Ask --> PC["Windows, browser, files,<br/>reminders, Gmail, Calendar"]
  Layer -->|safe| PC
```

The code is organised by job: `interface/` (what you see and talk to),
`brain/` (understanding and answering), `actions/` (doing things on the PC),
`memory/`, `platform/` (settings, security, local API) and `skills/`.
More: [How Grandpa is built](docs/architecture/overview.md) and
[Where everything is](docs/development/repo-structure.md).

## Docs

- [Install](docs/getting-started/installation.md) and [Settings](docs/getting-started/configuration.md)
- [Everyday use](docs/user-guide/everyday-use.md): reminders, voice, automation, fixing problems
- [Terminal interface](docs/user-guide/terminal-interface.md), [Wake word](docs/user-guide/wake-word.md), [Phone access](docs/user-guide/phone-access.md)
- [Security](docs/architecture/security.md)
- [Product plan](docs/product/PRODUCT-PLAN.md)

## Status

Grandpa is in active development by Hari Hara Sudhan. The chat, the orb,
voice, Windows control and reminders work daily; Grandpa's own models and
voice are being trained.

## License

See [LICENSE](LICENSE) and [NOTICE](NOTICE).
