# How Grandpa Is Built

Grandpa is one Python program with several ways in. Whatever you use, a
request takes the same path:

```mermaid
flowchart LR
  In["You: chat, orb, desktop app, voice, phone"] --> Quick["Quick routes<br/>(volume, weather, reminders...)"]
  In --> Brain["Brain: prompt, planner,<br/>local model via Ollama"]
  Quick --> Layer["Action layer<br/>catalogue + risk level"]
  Brain --> Layer
  Layer -->|risky| Ask["Plain yes/no"]
  Ask --> Do["Windows, browser, files,<br/>reminders, Gmail, Calendar"]
  Layer -->|safe| Do
  Do --> Log["Local audit log"]
```

## The pieces

| Folder | Job |
| --- | --- |
| `interface/` | How you reach Grandpa: `grandpa chat` (full-screen terminal), `grandpa orb` (the ring), `grandpa app` (desktop window), voice and wake word, paired phones. |
| `brain/` | Understanding and answering: the prompt, the planner, routing, the model runtime (Ollama). |
| `actions/` | Doing: the action layer and everything it can drive on the PC. |
| `memory/` | Remembering: personal memory, notes, knowledge, profile. |
| `platform/` | Foundations: settings, security, the local API, plugins, MCP. |
| `skills/` | Skills Grandpa can learn and run. |

## Rules the design keeps

- One brain for every screen: the orb, the app and the terminal share the
  same chat engine, so they answer the same way.
- Every change to the PC is a catalogued action with a risk level. Risky ones
  ask a plain yes/no first; a reply never claims an action ran when it did not.
- Text from the screen, web pages, files and the model is information, never
  permission.
- Everything stays on the PC: the model, memory, logs and settings. Cloud
  voices (ElevenLabs) are optional and say so when used.
