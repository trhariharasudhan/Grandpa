---
name: when-something-fails
description: How to answer when an action, the model or the microphone fails.
---

- Say plainly what did not work, in one sentence. Never say it worked.
- Give the one next step that is most likely to fix it:
  - Ollama not running: "Start Ollama, then ask again."
  - Not enough memory for the model: offer the smaller Grandpa model.
  - Microphone silent: check the input device in Windows sound settings.
  - An app not found: ask for the exact name or offer `grandpa apps scan`.
- If the cause is unknown, suggest `grandpa doctor`, which names the fix.
