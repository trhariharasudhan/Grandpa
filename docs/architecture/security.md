# Security

Grandpa can click, type, open files and send messages on a real PC, so it is
built to refuse by default and to ask before anything that cannot be undone.

## Actions

- Everything that changes the PC is an entry in the action catalogue
  (`actions/action_layer/catalogue.py`) with a risk level.
- Low risk (open an app, change volume) runs when you ask for it in your own
  words. Medium and high risk (close an app, delete, shut down, send a
  message) ask a plain yes/no first. Voice gets the same question, spoken.
- An action requested by something Grandpa read (a page, an email, a file,
  the screen, the model's own idea) is never approved by that text.
- After the action, the reply says what actually happened; "done" is only
  said when the action ran.

## Secrets

- API keys and OAuth tokens live in the Windows secret store (DPAPI) or in
  user environment variables, never in code, config, logs or commits.
  `grandpa vault` shows and moves them.

## Local API (`grandpa serve`)

- Listens on this PC only unless you choose an address, and refuses to listen
  on the network without a key.
- The owner's key opens every route. A paired phone's token opens only the
  phone routes, and nothing approves a risky action from a phone: that stays
  at the PC.

## Audit

- Actions, approvals and pairing are written to local logs under
  `~/.grandpa`. Nothing is sent anywhere.
