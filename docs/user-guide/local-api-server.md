# Local API (`grandpa serve`)

Phones and the home-server node talk to Grandpa through a small local API.
You only need it for those; chat, the orb and the desktop app do not use it.

```powershell
uv sync --extra server
grandpa serve                       # this PC only, 127.0.0.1:8000
grandpa serve --host 0.0.0.0        # your Wi-Fi too (needs the key)
```

## Key

On first start `grandpa serve` makes a key and keeps it in the Windows secret
store (`grandpa vault get server.api_key` shows it). Send it as
`Authorization: Bearer <key>`. `GRANDPA_API_KEY` overrides it. Without a key
(`--no-auth`) the server refuses any address other than this PC.

## Routes

| Route | Who | What |
| --- | --- | --- |
| `GET /health` | anyone | Is it up, which model. |
| `GET /v1/models` | key | Models Grandpa can answer with. |
| `POST /v1/chat/completions` | key | Model text only (OpenAI shape). No actions run. |
| `POST /v1/devices/pair` | anyone with a pairing code | A phone trades the code from `grandpa devices pair` for its token. |
| `/v1/devices/*` | key or phone token | The phone's command, voice, notifications and pending routes. |
| `/v1/approvals/*` | key | See, approve or deny actions waiting for a yes. |

Approving a risky action is never possible with a phone token.
