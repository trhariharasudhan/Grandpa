# Privacy

Grandpa runs on your own Windows PC. It has no account, no telemetry and no
analytics: nothing is sent to the Grandpa project.

## What stays on your PC

- Chats, memory, notes, reminders, settings and logs live in your Grandpa
  folder (`%USERPROFILE%\.grandpa`).
- The AI models run locally through Ollama. Speech-to-text and the default
  voices run locally too.
- You can read, change or delete all of it. Grandpa never deletes it on its
  own.

## When something leaves your PC

Only when you turn it on yourself:

| Feature | What is sent | To whom |
| --- | --- | --- |
| A cloud model (`@provider/model`) | The messages of that chat | The provider you chose, with your own API key |
| Gmail, Google Calendar | What the request needs (for example, today's events) | Google, after you sign in |
| ElevenLabs voice | The text being spoken | ElevenLabs, with your own API key |
| Phone access | Your messages and Grandpa's replies | Your own phone, over your Tailscale network |
| Web search and pages | The search words or page address | The site or search service |

Each of these is off until you set it up, and each uses your own key or
sign-in. Keys are kept in Windows environment variables or Grandpa's local
vault, never in the code or the logs.

## Questions

Open an issue at https://github.com/trhariharasudhan/Grandpa/issues.
