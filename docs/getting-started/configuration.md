# Settings

Grandpa keeps its settings in `%USERPROFILE%\.grandpa\config.toml`. The
first-run wizard (`grandpa setup`) writes it; change values with:

```powershell
grandpa config show
grandpa config set intelligence.default_model grandpa-mini:latest
grandpa config set speech.model small.en
```

## Common settings

| Setting | What it does |
| --- | --- |
| `intelligence.default_model` | The model Grandpa answers with. |
| `engine.ollama.host` | Where Ollama runs (keep it on this PC). |
| `speech.model` | Speech recognition size: `base.en` is faster, `small.en` hears better. |
| `server.host`, `server.port` | Where `grandpa serve` listens (default `127.0.0.1:8000`). |
| `server.device_llm` | Let a paired home-server node use this PC's model. Off by default. |

## Your data

Settings, reminders, notes, memory, logs and tokens all stay in
`%USERPROFILE%\.grandpa`. Keep that folder private; it is never in git.

## Keys

ElevenLabs, Brave search and other keys go in Windows user environment
variables (for example `ELEVENLABS_API_KEY`), never in `config.toml`.
