# GRANDPA Desktop: repository assessment and plan

Updated 2026-12-09 evening: phases 3, 4, 5 (backup), 6 (Files), 7 and 8
(notifications) moved to Done; see the tables.

Phase 1 of the GRANDPA Desktop brief (2026-12-09). Everything below was
checked in the code on `main` (commit `1508ba1`) or on Captain's laptop.
Status words: **Done**, **Partial**, **Missing**, **TBD**.

## 1. Current architecture

| Layer | What is there today | Evidence |
| --- | --- | --- |
| Desktop runtime | pywebview window using Microsoft WebView2 (the Edge engine), Python bridge `GrandpaApi` | `src/grandpa/frontend/app/window.py` |
| Frontend | Vanilla JS/CSS/HTML, about 1,770 lines of JS, own icon set, own Markdown renderer, strict CSP | `frontend/app/web/` |
| Backend | One Python package, about 134,000 lines: engine, action layer, memory, skills, MCP client, FastAPI server | `src/grandpa/` |
| Models | Ollama first; cloud providers through their official APIs (Groq and others); model routing | `ai/engine/`, `ai/runtime/` |
| Storage | `~/.grandpa` (config, memory store, runtime); app chats and settings in the WebView's localStorage | `database/`, `app.js` |
| Other front ends | Terminal chat (`grandpa`), full-screen TUI, orb ring (`grandpa orb`), phone pairing, tray | `frontend/cli`, `tui`, `ui`, `devices`, `tray.py` |
| Packaging | PyInstaller build to `dist\Grandpa\Grandpa.exe`; Start-menu shortcut script | `scripts/release/build_exe.ps1`, `scripts/install_app_shortcut.ps1` |
| Tests | 155 test folders/files; app + orb: 376 tests | `tests/` |

## 2. Feature inventory against the brief

### A. Main interface
| Feature | Status |
| --- | --- |
| Chat UI, sidebar (New chat, Search, Projects, Skills, Connectors, Memory) | Done |
| Conversation history and search | Done |
| Model selector | Done |
| File attachment and drag-and-drop | Done (preview: Partial) |
| Edit, retry, copy messages | Done |
| Streaming replies | Done |
| Markdown, code blocks with Copy, syntax colours, [text](link) links | Done (2026-12-09) |
| Light/dark themes, text size | Done |
| Keyboard shortcuts, command palette (Ctrl+K) | Done |
| Settings: General, Account, Privacy, Billing, Capabilities, Help | Done (2026-12-08) |

### B. AI workspace
| Feature | Status |
| --- | --- |
| Ollama local models, keep-alive, auto-start of Ollama | Done (auto-start 2026-12-09) |
| Cloud providers via official APIs | Done; rate limits are waited out and retried (`ai/engine/cloud.py`) |
| Model routing | Done: fallback order. A per-question small model was measured and rejected for answer quality (see `frontend/voice/assistant.py`); the default is now odin-fast (qwen3 4B instruct), which does not reason in its reply |
| Persistent memory, projects with instructions | Done |
| Personal preferences in every message | Done (app) |
| Document understanding | Partial |

### C. Agents and automation
| Feature | Status |
| --- | --- |
| Tool calling through the action layer with risk levels | Done |
| Approval before risky actions | Done |
| Multi-step plans, workflows, scheduler | Done in backend; app view of progress: Partial |
| MCP client and app Connectors page (add, test, toggle, remove) | Done |
| Execution log visible in the app | Done: tool output is a quiet step that opens to its full log (2026-12-09) |

### D. File and coding workspace
| Feature | Status |
| --- | --- |
| File explorer, file preview, Git diff viewer inside the app (Files view) | Done, read-only (2026-12-09) |
| Terminal panel inside the app | Planned: commands keep going through the action layer with approval |
| File create/edit through tools | Done (backend, with approval) |
| Isolated code execution | TBD (needs a sandbox decision) |

### E. Desktop integration
| Feature | Status |
| --- | --- |
| Voice in/out | Done (English); Tamil STT: Partial |
| System tray, start with Windows, orb hotkey | Done |
| Windows notifications from the app | Done: reply-ready notification and taskbar flash (2026-12-09) |
| Secure credential storage | Done (`core/security/secret_store.py`; keys in user env vars) |
| Auto-update | Missing |
| Installer | Inno Setup script ready (`scripts/release/build_installer.ps1`); needs Inno Setup installed. Code signing: not planned (free tools only) |

### F. Identity
Gold sail mark, purple accent, animated logo and launch splash, own icons:
**Done** (2026-12-08/09). Animated taskbar icon: Windows does not animate
taskbar icons; the alternative is a taskbar progress glow while Grandpa
thinks (planned, Phase 8).

## 3. Recommended desktop architecture

**Keep pywebview + WebView2 + the Python backend. Do not move to Tauri +
React now.** Reasons:

1. Same engine. Tauri on Windows also renders with WebView2, so the window
   would not draw faster.
2. Speed is the model, not the UI. A reply's time is Ollama's time on a
   Ryzen 5 7520U; the UI work per message is milliseconds.
3. Build blockers. Smart App Control on the laptop blocks unsigned local
   builds; Rust already needs `scripts\install_native.ps1`. A Tauri shell
   would add the same signing problem to every build.
4. Cost. 1,770 lines of working JS, 376 passing UI tests and the Python
   bridge would all be rewritten for no user-visible gain.

Revisit Tauri only if one of these becomes true: the PyInstaller bundle is
too big to ship, the app needs native features pywebview cannot reach, or a
signing certificate is in hand and a single small installer is the goal.
React/TypeScript can come in later for new big panels (file workspace) as an
isolated bundle if the vanilla code gets hard to keep tidy.

## 4. Roadmap (next phases)

| Phase | Work | Size |
| --- | --- | --- |
| 3 polish | Syntax colours in code blocks, file preview, execution log panel | M |
| 4 | Fast-model routing (small model for short questions), Groq rate-limit wait-and-retry | M |
| 5 | Move app chats from localStorage to the Grandpa store so terminal, app and orb share them | M, schema change: needs Captain's yes |
| 6 | Workspace panel: file tree, read-only diff viewer, terminal output panel (commands still through the action layer and approvals) | L |
| 7 | Connectors page wired to the MCP client: list, add, enable, test | M |
| 8 | Windows notifications, taskbar progress while thinking, Tamil STT | M |
| 9 | Full Windows test run, performance pass, bug list | M |
| 10 | Installer (Inno Setup around the PyInstaller folder), update check, code signing | L, signing needs a paid certificate |

## 5. Risks

- **Signing:** without a certificate, Smart App Control blocks the .exe on
  other PCs. Alternative until then: the Start-menu shortcut install.
- **Cloud fallback:** the free Groq tier rate-limits; local first plus a
  retry message is the plan.
- **Chats in localStorage:** clearing WebView data loses app chats; Phase 5
  fixes it, but it changes where data lives, so it needs approval first.
- **Laptop limits:** 16 GB RAM; keep one model loaded at a time.
