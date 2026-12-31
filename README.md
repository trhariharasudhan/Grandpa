<p align="center">
  <img src="web/public/mark.svg" alt="Grandpa" width="88">
</p>

<h1 align="center">Grandpa</h1>

<p align="center">
  <b>An AI assistant that lives on your Windows PC.</b><br>
  Chat in the terminal or the desktop app, in English, Tamil or Thanglish.<br>
  Free. Your chats stay on your computer.
</p>

<p align="center">
  <a href="https://trhariharasudhan.github.io/Grandpa/">Website</a> ·
  <a href="#install">Install</a> ·
  <a href="#will-it-run-on-my-pc">Requirements</a> ·
  <a href="#privacy">Privacy</a> ·
  <a href="../../issues">Report a problem</a>
</p>

---

## See it work

<p align="center">
  <a href="https://trhariharasudhan.github.io/Grandpa/#demo">
    <img src="web/public/media/grandpa-demo-poster.jpg" alt="Grandpa demo video: download, install, chat in the terminal and the desktop app" width="820">
  </a>
  <br>
  <a href="https://trhariharasudhan.github.io/Grandpa/#demo"><b>Watch the demo</b></a>: download, install, then chat in the terminal and the desktop app.
</p>

## What Grandpa is

Grandpa runs its AI models on your own computer instead of a company's
servers. You talk to it the way you talk to a friend who knows computers:

- **"Explain this error in simple words."** Paste it in; it walks you through the fix.
- **"Remind me at 6 to call amma."** It saves the reminder and tells you when it is due.
- **"Summarise this PDF."** Drop a file into the app and ask about it.
- **"Indha code-a explain pannu."** It understands Tamil and Thanglish too.

It remembers what you tell it, and you can see, edit and delete every memory.

## Two ways in

| | What it is | Price |
|---|---|---|
| **Terminal** | A full-screen AI chat in your terminal. Type `grandpa`. | Free |
| **Desktop app** | Saved chats, projects, files, memory, voice typing and a hands-free voice mode in one window. | Free |
| **Grandpa Spider** | A small ring on your screen that hears you, sees your screen and works your PC by voice. | In testing |

The terminal and the app only chat; they never change anything on your PC.

## Install

> The first public release is being finished. These steps work from that release.

**Installer:** download `Grandpa-Setup.exe` from the
[Releases](../../releases) page and run it.

**One line in PowerShell:**

```powershell
irm https://trhariharasudhan.github.io/Grandpa/install.ps1 | iex
```

This checks your PC, installs the free local AI runtime, installs Grandpa,
then downloads the AI model that fits your PC and Grandpa's offline voices.
It needs no admin rights, and it changes nothing if a release is not out yet.

### "Windows protected your PC"

Grandpa is not code-signed yet, so Windows may warn you the first time.
Click **More info**, then **Run anyway**. If Windows 11's **Smart App
Control** is on, it may block Grandpa completely; this is a known limit of
unsigned apps and is listed in the [known issues](#known-issues).

## Will it run on my PC?

Grandpa picks the model that fits your computer. You can switch any time.

| | Lite | Recommended | Best |
|---|---|---|---|
| Memory (RAM) | 8 GB | 16 GB | 32 GB, or a graphics card with 8 GB |
| Processor | 4 cores, 2018 or newer | Ryzen 5 / Core i5, 2020 or newer | Ryzen 7 / Core i7 or better |
| Free disk space | 4 GB | 8 GB | 15 GB |
| Model | odin-mini (0.4 GB) | odin-fast (2.5 GB) | odin-brain (5.2 GB) |

Windows 10 or 11, 64-bit. A microphone if you want to talk to Grandpa.

On our everyday test laptop (Ryzen 5 7520U, 16 GB, no graphics card)
odin-fast replies at about 7 tokens a second, close to reading speed.
More measurements are on the [website](https://trhariharasudhan.github.io/Grandpa/#models).

## Privacy

- The AI models, speech recognition and voices run on your PC.
- Your chats, files and memories are stored on your computer and are not sent to us. There is no telemetry.
- Grandpa goes online only for things you ask for or turn on: a web search you ask for, an optional sign-in, optional cloud services that need your own key, and a check for new versions.

Full details: [privacy](https://trhariharasudhan.github.io/Grandpa/privacy.html).

## Known issues

- Not code-signed yet: Windows SmartScreen warns on first run, and Smart App Control (if on) can block Grandpa.
- On a PC without a graphics card, long answers take a few seconds to start speaking.
- Tamil voice: numbers inside Tamil sentences are skipped for now.

## Help and feedback

Found a bug or have an idea? [Open an issue](../../issues). Please include your
Windows version, your PC's RAM and what you typed or said.

## About this repository

This repository holds Grandpa's website (`web/`, Next.js + TypeScript + Tailwind, exported as static files), the one-line installer and
the release downloads. Grandpa's source code is private.

Grandpa is built by Hari Hara Sudhan at [Trident](https://trident-tech.vercel.app).
The open-source software and AI models it uses keep their own licences; they
are listed in the NOTICE file installed with Grandpa. See [LICENSE](LICENSE).
