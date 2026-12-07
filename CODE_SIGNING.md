# Code signing policy

Status: **planned**. Grandpa's Windows builds are not signed yet.

Grandpa plans to apply to the SignPath Foundation open-source program. Once
accepted, Windows release files will carry:

> Free code signing provided by [SignPath.io](https://signpath.io),
> certificate by [SignPath Foundation](https://signpath.org).

## What would be signed

- `Grandpa.exe` (the desktop app)
- the `grandpa_native` Rust module (`.pyd`)

Only files built by GitHub Actions from this public repository
(`trhariharasudhan/Grandpa`) are sent for signing. Nothing built on a
personal PC is signed. Third-party libraries keep their own signatures.

## Roles

| Role | Who |
| --- | --- |
| Author, reviewer and approver | Hari Hara Sudhan ([@trhariharasudhan](https://github.com/trhariharasudhan)) |

Every signing request is approved by hand. The maintainer's GitHub and
SignPath accounts use two-factor sign-in.

## Privacy

See [PRIVACY.md](PRIVACY.md). Grandpa sends nothing to the project; data
leaves the PC only for features the user turns on.
