# Changelog

## Unreleased

- One codebase, organised by job: `src/grandpa/` is `interface/`, `brain/`,
  `actions/`, `memory/`, `platform/` and `skills/`.
- Python only: the native extension workspace and every fast path that
  depended on it are gone.
- New local API (`grandpa serve`): health, paired devices, approvals and plain
  model text. Phones and the home-server node use it.
- `grandpa chat` opens the full-screen terminal app; `grandpa orb` is the
  ring; `grandpa app` is the desktop app; `grandpa do` runs one command.
- Grandpa talks like a friend, answers headline questions from a live search,
  and never claims an action ran when it did not.
