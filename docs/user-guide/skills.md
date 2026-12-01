# Skills

Grandpa has two kinds of skill, listed together by `grandpa skill list`.

| Kind | What it is | Example |
| --- | --- | --- |
| Action skills | Built into Grandpa; they do something on the PC and carry a risk level. | open an app, organise Downloads |
| Guide skills | A folder with a `SKILL.md`: written know-how Grandpa follows. | `morning-briefing`, `when-something-fails` |

## Commands

```powershell
grandpa skill list                     # everything, with risk levels
grandpa skill show morning-briefing
grandpa skill run morning-briefing
grandpa skill run <action> -a key=value --dry-run
grandpa skill add D:\my-skills\pack-bag   # a folder with SKILL.md
grandpa skill remove pack-bag             # only skills you added
```

## Write a guide skill

```markdown
---
name: pack-bag
description: What to check before I leave for the office.
---

Laptop, charger, water bottle, ID card. Ask if the umbrella is needed when
rain is forecast.
```

Names are lowercase words joined by `-`. Your skills live in
`%USERPROFILE%\.grandpa\prompt-skills\<name>\SKILL.md (the desktop app's Skills page uses the same folder)`; a skill there with the same
name as a built-in one replaces it. The format is the one coding agents use,
so the same file also guides work on Grandpa itself (see
`.claude/skills/grandpa-dev`).
