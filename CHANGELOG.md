# Changelog

All notable changes to grandpa are documented in this file.

> Historical entries may describe integrations or experimental subsystems that
> have since been retired. See the current README and user guide for supported
> product scope.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

### Changed

- **Tools that can act are tiered rather than all gated or all trusted.**
  Fourteen tools could change something with no confirmation, reachable
  unprompted from a saved manifest. Gating all fourteen would have made
  memory and knowledge writes ask on every call, and an unusable gate gets
  disabled or clicked through, which is worse than a bound that holds
  silently. So:

  * **Prompted** (irreversible, or reaching arbitrary code): `apply_patch`,
    `code_interpreter`, `repl`, alongside the already-gated `shell_exec`,
    `git_commit` and `skill_manage`.
  * **Bounded, not prompted**: `file_write` (the file domain's roots),
    `db_query` (a stored step may not set `read_only=False`),
    `text_to_speech` (now confined to `GRANDPA_HOME/audio`), and
    `http_request` / `web_search` (already SSRF-guarded).
  * **Left ungated**: the memory, knowledge-graph and user-profile writers,
    which write inside Grandpa's own home and are what a skill uses
    constantly.

  Two of the last group did not actually meet that condition:
  `memory_manage` and `user_profile_manage` defaulted to the hardcoded
  literals `~/.grandpa/MEMORY.md` and `~/.grandpa/USER.md` and ignored
  `GRANDPA_HOME`. They honour it now, and a test checks the claim rather
  than restating it.

### Fixed

- **A test could write anywhere on the machine.** The actuation guard replaces
  every implementation the catalogue names; it does not replace the
  filesystem, and `FileWriteTool` is a tool rather than a catalogued action.
  So when a mutation run removed that tool's own path guard -- which is what a
  mutation run is for -- a test asserting the refusal against real absolute
  paths wrote `x` over a real `~/.ssh/authorized_keys` and a real
  `~/.grandpa/config.toml`. Every Python-level write in a test is now confined
  to the test's own scratch space: `open` in writing modes, the `pathlib`
  mutators, the `os` removers and movers, and `shutil`'s copy and delete
  helpers. A test that needs to write elsewhere opts out with the existing
  `real_actions` marker.

- **Grandpa's own state landed wherever the process was started.**
  `RUNTIME_DIR`, `DEFAULT_USER_SKILLS_DB` and `DEFAULT_OPERATOR_DB` were
  relative paths, so the audit log, the desktop operator's history and saved
  user skills followed the working directory: running the CLI from one place
  and the server from another gave two installations that could not see each
  other's data. They are rooted under `GRANDPA_HOME` now. Anything left at an
  old relative location is reported by `grandpa doctor` -- named, with the new
  location, and left alone. It is not migrated (that would have to guess which
  `./runtime` is the real one) and not deleted.

- **The knowledge store and the browser-agent database were written into the
  code tree.** Both defaulted to `ROOT/runtime/...`, which in an installed
  layout is site-packages. Now under `GRANDPA_HOME`.

- **Six config defaults ignored `GRANDPA_HOME`.** `audit.db`, `memory.db`,
  `traces.db`, `sessions.db`, `agents.db` and `telemetry.db` were evaluated as
  dataclass defaults at class-definition time, before anything could set the
  variable, so they pointed at the real `~/.grandpa` whatever the
  configuration said -- which is how a test run wrote an audit database into a
  real home directory. They resolve when the config object is built now.

- **The browser session file ignored it too.** `browser_session_state.json`
  used `Path.home() / ".grandpa"` directly at module level.

- **The suite was creating `MagicMock/...` directories in the repository.** A
  mocked config left `security.audit_log_path` as a `MagicMock`, and the
  security setup made a directory out of the repr of it: 319 sqlite files
  across two checkouts. `.gitignore` had been taught to hide the symptom.
  Fixed at the cause, and the litter is deleted.

- **An empty `allowed_dirs` meant "allow everything".** `file_read` and
  `file_write` each returned `True` from their path guard when the list was
  empty, and nothing ever passed a list -- the registry builds both tools with
  no arguments -- so the guard was inert in every configuration Grandpa runs
  in. `file_write` could write any path on the disk, including
  `~/.grandpa/skills/`, where a manifest is deferred execution. Unconfigured
  now means the file domain's own roots (`safe_roots()` plus
  `FileSafetyPolicy`, the policy `grandpa.actions.files` already applies to the user's
  file actions, rather than a second opinion invented for tools), and an
  explicitly empty list means nowhere. System directories, `~/.ssh`,
  `~/.grandpa` and browser profiles are refused inside the roots as well as
  outside them.

- **`file_read` said whether a file it may not read exists.** The existence
  check ran before the path guard, so "File not found" and "Access denied"
  distinguished a missing protected file from a present one. The guard runs
  first now.

- **A skill manifest did not have to say who wrote it.** `SkillManager
  .discover()` loaded every manifest under `~/.grandpa/skills/`, and
  `skill_manage` is a model-facing tool that writes exactly those files. A
  manifest now records `provenance`, and one that says `model`, says `agent`,
  or says nothing does not load unless someone agrees. `skill_manage` stamps
  `provenance = "model"` on what it writes. A manifest a person wrote by hand
  is in the "says nothing" group and will not load until they add
  `provenance = "user"` or answer the prompt -- unmarked has to be the
  untrusted state, or the marking means nothing.

- **A stored skill step could turn `db_query`'s `read_only` off.** That gives
  DROP, DELETE, UPDATE and TRUNCATE against any SQLite file or PostgreSQL URL
  the same step names, and `db_query` is not confirmation-gated. A manifest
  step is deferred execution, so the safe value is forced for steps that come
  out of storage. An interactive caller is unaffected.

### Removed

- **`local_actions.py`.** 2231 lines holding the phrase parsers, the tier
  decision, the executor and the audit trail at once, with `handle_local_action`
  threading all four. It is now `grandpa/actions/local/`: `parsers` (1215 lines),
  `execute` (401), `permissions` (326), `router` (298), `audit` (57) and
  `types` (10), layered in that order with no cycles. Every importer is
  repointed and there is no shim -- `from grandpa.actions.local import
  handle_local_action` is the whole public surface, and
  `grandpa.local_actions` no longer exists. Six helpers that now cross a module
  boundary lost their leading underscore.

- **The five browser stubs.** `browser_click`, `browser_focus`,
  `browser_reload`, `browser_form_fill` and `browser_download` each returned
  `requires_confirmation` and then completed nothing -- no code clicked,
  focused, reloaded, filled or downloaded. Two of them were on pc_control's
  approval list, so a person could be asked to approve something that could
  not happen, which is worse than not offering it: they agreed to an action
  and nothing followed. Gone from the risk tables, the approval list, the
  dispatch map, `browser_control` and the catalogue's exclusions.

- **`browser_media`.** Catalogued as "report the media playing in the visible
  browser window"; its implementation always returned `unsupported`, because
  visible-page media control needs a browser adapter that does not exist.

- **The `media|`, `form_fill|`, `download|` and `task|` phrase routes.** The
  chat and voice phrases that fed the above ("play video", "fill X with Y",
  "download this file", "remember browser task X"). `browser_task` itself is
  **kept**: unlike the others it does something real, recording an activity row
  that `BrowserContextStore.recent()` reads back for browser awareness and the
  diagnostics route. It is now reached through the action layer only.

- **Chrome profile selection.** `run_chrome_profile_selection` drove the
  "Who's using Chrome?" screen by building a vision graph, matching profile
  names by fuzzy string similarity, and clicking at the matched coordinates --
  a click at coordinates chosen by a text match, with no confirmation. The
  phrase route and the implementation are both gone. `launch_app` still
  *reports* the chooser (`chrome_profile_chooser`), because saying what is on
  screen is not the same as clicking it.

### Fixed

- **The skill-authoring surface no longer rests on one guard.** The escalation
  report closed with "that conclusion rests entirely on the SSRF guard": the
  only thing keeping a model from writing a user skill through
  `POST /v1/user-skills/create` was `check_ssrf` refusing loopback. A saved
  skill is deferred execution with nobody present when it runs, so it now has
  three independent layers instead of one. The guard is pinned by a regression
  test that fails if it is loosened or if the tool stops consulting it; the
  create endpoint rejects a step whose params name an action and reads each
  step's risk from the registry rather than from the request, so the request
  that returned 200 and reached the screen lock is now a 400; and `_pc_action`
  still refuses a params-named action when it runs. Each is tested with the
  others assumed absent.

- **`skill_manage` could write a skill manifest unprompted.** It is
  model-facing and had no `requires_confirmation`, so a model could author a
  TOML manifest under `~/.grandpa/skills/` whose steps name tools, to be run
  later by somebody else. It is now confirmation-gated. The flag is per-tool,
  because `ToolExecutor` reads it before dispatch and cannot see the
  arguments, so `list` and `load` are gated too -- a prompt on two reads, in
  exchange for closing the write.

- **The intent router believed its own risk labels.** It is the one route that
  executes with `dry_run=False`, and it stamped every match
  `LOW`/`approval_required=False` without asking the registry -- while one row
  already disagreed (`summarize current desktop state` names a MEDIUM skill).
  Nothing acting was reachable, so nothing had gone wrong; it was safe because
  of what the table contained, not because of a check. Risk now comes from the
  registry, and a skill needing approval is refused there, because a routed
  request has nobody to ask.

- **Two more direct `pc_control` doors closed.** The autonomous agent read the
  desktop through `pc_control.run_local_action` in both its observation phase
  and its context gatherer. Both are hard-coded dry-run reads, so neither was a
  hole; both now go through the action layer like every other route.

- **A saved skill could rename the action it performed.** A runtime skill
  registered as a read built its payload with
  `params.get("action_type", action_type)`, and a runtime skill's params come
  from a *stored* workflow step. So `POST /v1/user-skills/create` accepted a
  `desktop.summary` step declaring `risk_level: LOW` whose params named
  `system_lock`, and the screen locked the next time that skill's trigger
  phrase was said. What a capability *is* is now fixed where it is registered;
  a params-named action is refused and says so; and these skills go through the
  action layer instead of straight to `pc_control`, so one policy and one audit
  trail cover them.

- **Saving a skill that acts is now approved when it is saved.** A saved skill
  is deferred execution: it runs later, on a trigger phrase, with nobody
  reading its steps. Storing one whose steps change the PC now asks first and
  lists those steps, and a caller with no way to ask -- which is exactly the
  HTTP API -- cannot store one at all. Each step's risk is read from the
  registry rather than from the step, which declared its own.

- **Four tool subjects existed but could not be named.** The tiered catalogue
  lets the model fetch a domain with `load_tools`, and the list of subjects it
  could ask for was typed by hand into the system prompt. The clock, calendar,
  mail and web were added to the catalogue without it, so 33 catalogued actions
  were loadable in principle and reachable only by guessing the subject name.
  The list is now generated from `DOMAINS` and sorted, which keeps it both
  correct as the catalogue grows and byte-identical between requests, as the
  prompt cache needs. Measured effect: with the subjects named, the model
  loads `calendar` and `mail` correctly for goals it previously refused.

- **Volume control never worked with a current pycaw.** `volume_set` called
  `AudioUtilities.GetSpeakers().Activate(...)`, but pycaw now returns an
  `AudioDevice` wrapper with no `Activate` method, so every attempt raised
  `AttributeError` — which the caller swallowed into "the optional pycaw
  backend is missing". With pycaw installed and working, volume control still
  reported itself as unavailable. Both shapes of the pycaw API are handled now,
  and a genuine failure reports the real error instead of blaming an absent
  package.

### Added

- **`pycaw` and `comtypes` are default dependencies on Windows.** They were an
  optional extra, which meant a default install could not read or set its own
  volume — and the failure was worse than absence, because a model asked "what
  is my volume set to" simply invented a number. Both are small and pure
  Python. `screen-brightness-control` stays in the `desktop-hardware` extra:
  it needs WMI or DDC/CI support that many external monitors and virtual
  machines do not have, so requiring it would buy nothing on that hardware.

### Removed

- **`grandpa ask --research`** and its companion flag **`--knowledge-db`**.
  The flag imported `grandpa.brain.agents.research_loop`, a module that never
  existed, so every use crashed with `ModuleNotFoundError`. The unused
  `tests/server/test_optional_research_router.py` was removed with it; no
  `/api/research` route ever existed.
- **`grandpa workflow`** and its subcommands **`workflow list`**,
  **`workflow run`**, and **`workflow status`**. `list` could never find a
  workflow, `run` printed "Workflow '<name>' started." without executing
  anything, and `status` printed a hardcoded string.
  `grandpa.actions.workflow.engine` remains as a library with no CLI.
- `grandpa.desktop_automation.emergency_stop_placeholder()`, a stub. The real
  emergency stop is in `grandpa.actions.pc_control`.
- The `react` and `monitor` entries from the builtin agent import list; neither
  module existed. `react` is still available as an alias of `native_react`.

### Changed

- `grandpa search` and chat web search use DuckDuckGo (through the bundled
  `ddgs` dependency) when no Brave, Bing, or Serper API key is set, instead of
  reporting "not configured". A keyed provider is still used when its key is
  present, and `GRANDPA_WEB_SEARCH_PROVIDER` still selects one explicitly.
- A builtin agent that fails to import now logs a warning instead of being
  skipped silently.

### Fixed

- Browser smart navigation no longer reports "Scrolled page towards heading…"
  or "Scrolled N times…". Scrolling is not implemented, and those paths now
  return `unsupported`.
- "click the highlighted button" now returns `unsupported`. Previously its
  parser reported `handled`, so the command asked for confirmation and queued
  an approval for an action that cannot run.

## [1.0.1] - 2026-05-17

A patch release that closes the auto-update gap so the analytics
module added in #351 actually reaches users on the desktop, adds
runtime opt-out for that analytics, fixes the misleading upgrade
hint the CLI was printing, and lands the ACE optimizer alongside
DSPy and GEPA.

### Added

**ACE agent optimizer** (`learning/agents/ace_optimizer.py`). Adds
[ACE](https://github.com/ace-agent/ace) as a third agent-learning
policy alongside DSPy and GEPA. Where DSPy bootstraps few-shot
examples and GEPA evolves prompt populations, ACE evolves a textual
*playbook* of strategies the agent reads at inference time, updated
by a Generator / Reflector / Curator triad. Pick via
`[learning.agent] policy = "ace"`. Setup is manual (ACE isn't on
PyPI and isn't a properly-packaged Python project as of v1.0.1) —
see `docs/learning/ace.md` for the install path and trace-adapter
behavior.

**`Grandpa self-update`** subcommand. Detects how grandpa was
installed (pip, uv tool, editable git checkout) by inspecting
`grandpa.__file__`, then runs the right upgrade command. Supports
`--check` (print the command without running) and `-y` (skip the
confirmation prompt). The post-command "new version available" hint
now points users at this command instead of guessing at the right
flow.

**Analytics env-var opt-out** (`DO_NOT_TRACK`, `grandpa_NO_ANALYTICS`).
Tanvir's analytics module (#351) only respected the
`[analytics] enabled` config-file setting. Both env vars are now
honored in `is_analytics_enabled()` and in the install.sh beacon
script. Any truthy value (`1`, `true`, `yes`, `on`) disables for
that process; env opt-out takes precedence over the config file.
Documented under a new "Opting out" section in `docs/telemetry.md`.

### Changed

**Version-check trigger widened.** The "new version available" hint
in `_version_check.py` used to fire only on `{ask, chat, serve}` and
hardcoded the wrong upgrade command (`git pull && uv sync` — only
correct for editable installs). Now fires on every interactive
command (`doctor`, `init`, `quickstart`, `model`, `agents`, `skill`,
`memory`, `bench`, `telemetry`, `config`, `eval`, `optimize`, plus
the original three) and uses install-detection to print the right
upgrade command. Honors `Grandpa_NO_UPDATE_CHECK=1` and `CI=true` to
stay silent in automation.

### Migration from 1.0.0

- **Importing `is_analytics_enabled`?** Same signature; behavior now
  short-circuits on env opt-out before checking the config. Callers
  that want the raw "is the config flag set" semantic should read
  `cfg.enabled` directly.
- **Editable-git users running `Grandpa self-update`** get the
  detected `git pull && uv sync` command pointed at their actual
  checkout, not `~/grandpa`. If you'd come to rely on the
  hardcoded path, update your muscle memory.

## [1.0.0] - 2026-05-15

The five-primitive architecture (Intelligence, Engine, Agents,
Tools & Memory, Learning) is now stable, with efficiency and
on-device learning as first-class capabilities alongside accuracy.
Companion blog post:
[From Minions to grandpa: A Retrospective on Two Years in Local AI](https://hazyresearch.stanford.edu/blog/2026-05-19-minions-to-grandpa-retrospective).

### Highlights

**Five composable primitives.** Intelligence, Engine, Agents, Tools & Memory,
and Learning each sit behind a single typed interface — any slot is
substitutable without touching the rest. The composition layer is
`GrandpaSystem` in `src/grandpa/platform/system.py`, driven by a TOML config.

**Built-in agents across three execution modes.** Eight agents spanning a
single-turn chat baseline, a deep-research agent with inline citations,
a CodeAct-style coder, and a continuous monitor with memory compression
for long-horizon workflows. Execution modes cover on-demand, scheduled,
and continuous.

**Starter presets.** Eight preset configs installable via
`Grandpa init --preset <name>` bundle an agent with a hardware-appropriate
engine, connectors, and tools. Variants cover Apple Silicon, Linux GPU
servers, and CPU-only laptops, plus a quickstart for LLM-guided spec search.

**Inference engines.** Four first-class local engines (Ollama, vLLM, SGLang,
llama.cpp) and five cloud providers (OpenAI, Anthropic, Google Gemini,
OpenRouter, MiniMax) sit behind a single `Engine` interface. Discovery
in `engine/_discovery.py` picks a sensible default per host.

### Added — hybrid local-cloud capabilities

**Per-query routing via a query-complexity analyzer**
(`src/grandpa/brain/learning/routing/complexity.py`). Produces a 0.0–1.0
complexity score with code/math/reasoning signals and a suggested token
budget, populating `RoutingContext` so easy queries stay local and only
queries that need frontier capability escalate.

**LLM-guided spec search** (`src/grandpa/brain/learning/spec_search/`).
`SpecSearchOrchestrator` wires diagnose → plan → execute → gate into a
single learning session: a frontier model reads traces, proposes
coordinated edits across all five primitives, and a held-out benchmark
gate (`gate/benchmark_gate.py`, `gate/regression.py`, `gate/cold_start.py`)
accepts only non-regressing edits. Ships with the `spec-search-quickstart`
preset and a runnable tutorial at `examples/grandpa/spec_search_quickstart.py`.

**Six hybrid coordination paradigms** in `src/grandpa/brain/agents/hybrid/`.
Each paradigm pairs a local student with a frontier cloud teacher under
a different orchestration shape, as `LocalCloudAgent` subclasses:

- `minions` — reactive single-local + single-cloud loop
- `conductor` — static DAG planner
- `advisors` — executor ↔ advisor loop
- `archon` — generate → rank → fuse
- `skillorchestra` — per-query router across local skills
- `toolorchestra` — RL'd local model with a tool pool

A runner CLI (`python -m grandpa.brain.agents.hybrid.runner --cell <name>`)
and a 35-cell experiment registry (one TOML per method × benchmark ×
model triple) let researchers run, score, and compare these on equal
footing. Includes a Modal-backed SWE-bench-Verified harness scorer
(`evals/scorers/swebench_harness.py`).

### Added — efficiency as a first-class constraint

**Hardware-agnostic energy telemetry at 50ms resolution** across NVIDIA
(`telemetry/energy_nvidia.py`), AMD (`telemetry/energy_amd.py`), Apple
Silicon (`telemetry/energy_apple.py`), and Intel RAPL
(`telemetry/energy_rapl.py`). Energy, dollar cost, FLOPs, and latency
are treated as evaluation targets alongside accuracy.

**Instrumentation for FLOPs, batch, steady-state, ITL, phase energy, and
vLLM-specific metrics.** Joined per-query by the aggregator
(`telemetry/aggregator.py`) so traces carry accuracy + efficiency together.

### Added — local learning loop

**Closed-loop optimization across the stack** — model weights via SFT
(`learning/intelligence/sft_trainer.py`) and GRPO
(`learning/intelligence/grpo_trainer.py` plus an orchestrator-specific
variant under `learning/intelligence/orchestrator/`), prompts via DSPy
(`learning/agents/dspy_optimizer.py`), agent logic via GEPA
(`learning/agents/gepa_optimizer.py`), and engine + stack configuration
via LLM-guided spec search. `LearningOrchestrator` coordinates triggers
and applies optimizer overlays at discovery time so improvements compound
across primitives.

### Added — cross-framework evaluation

**External agentic-framework evaluation via subprocess.** The
`evals/backends/external/` subpackage wraps Hermes Agent and OpenClaw as
one-shot subprocess backends behind the existing `InferenceBackend` ABC.
The `evals/comparison/` toolkit provides path + commit-pin enforcement
(`third_party.py`), config templating (`make_configs.py`), and LaTeX
table generation (`table_gen.py`).

Ships with a new optional extra `framework-comparison` (depends on
`polars`), a `live_external` pytest marker for integration tests
requiring real foreign-framework installations, and a `ToolOrchestra`
evaluation dataset (`evals/datasets/toolorchestra.py`) alongside the
existing 30+ benchmark suite.

### Added — Skills System (Plans 1, 2A, 2B)

- **Skills core** — every skill is a tool. Skills appear in a system prompt catalog, agents invoke them on demand, content (pipeline results, markdown instructions, or both) gets injected into context.
  - `SkillManifest` + `SkillStep` types with tags, depends, invocation flags, markdown content
  - `SkillManager` — discovery, precedence resolution, catalog XML generation, tool wrapping
  - `SkillTool(BaseTool)` — auto-extracts parameters from step argument templates
  - `SkillExecutor` — sequential pipeline execution with sub-skill delegation
  - Dependency graph with cycle detection, max depth enforcement, capability unions
  - Security: four trust tiers (bundled/indexed/unreviewed/workspace), capability-gated enforcement
  - Skill index module for git-backed registry search

- **agentskills.io spec adoption** — canonical `SKILL.md` format with YAML frontmatter following the [agentskills.io](https://agentskills.io/specification) open standard.
  - `SkillParser` with strict spec validation + tolerant field mapping via `FIELD_MAPPING` table
  - `ToolTranslator` for external tool name translation (Bash -> shell_exec, Read -> file_read, etc.)
  - Source resolvers: `HermesResolver`, `OpenClawResolver`, `GitHubResolver`
  - `SkillImporter` with provenance tracking (`.source` metadata files), optional script import
  - Sourced subdirectory layout (`~/.grandpa/skills/<source>/<name>/`)

- **Skills learning loop** — trace tagging, pattern discovery, DSPy/GEPA optimization.
  - Trace metadata tagging: `skill`, `skill_source`, `skill_kind` flow through ToolExecutor -> TraceCollector -> TraceStep
  - `SkillDiscovery` wired into `SkillManager.discover_from_traces()` with kebab name normalization
  - `SkillOptimizer` — per-skill DSPy/GEPA wrapper that buckets traces and writes sidecar overlays
  - `SkillOverlay` — sidecar storage at `~/.grandpa/learning/skills/<name>/optimized.toml`
  - `SkillManager._load_overlays()` applies optimized descriptions + few-shot examples at discovery time
  - `LearningOrchestrator._maybe_optimize_skills()` — opt-in auto-trigger

- **Skills benchmark harness** — 4-condition PinchBench evaluation.
  - I3 fix: `skill_few_shot_examples` wired through SystemBuilder -> `_run_agent` -> `ToolUsingAgent` -> `native_react.REACT_SYSTEM_PROMPT`
  - `SkillBenchmarkRunner` — 4-condition x N-seed x M-task sweep with markdown report
  - `GrandpaAgentBackend` accepts `skills_enabled` and `overlay_dir` kwargs
  - Conditions: `no_skills`, `skills_on`, `skills_optimized_dspy`, `skills_optimized_gepa`

- **CLI commands:**
  - `Grandpa skill list` / `info` / `run` / `install` / `sync` / `sources` / `update` / `remove` / `search`
  - `Grandpa skill discover` — mine traces for recurring tool patterns
  - `Grandpa skill show-overlay` — inspect optimization output
  - `Grandpa optimize skills` — run DSPy/GEPA per-skill optimization
  - `Grandpa bench skills` — run the PinchBench skills benchmark

- **Agent prompt improvement:**
  - `native_react.REACT_SYSTEM_PROMPT` now includes "Using Skills" guidance that teaches agents to distinguish executable vs. instructional skill responses
  - `{skill_examples}` placeholder for optimized few-shot example injection

- **Configuration:**
  - `[skills]` section: `enabled`, `skills_dir`, `active`, `auto_discover`, `auto_sync`, `max_depth`, `sandbox_dangerous`
  - `[[skills.sources]]` section: `source`, `url`, `filter`, `auto_update`
  - `[learning.skills]` section: `auto_optimize`, `optimizer`, `min_traces_per_skill`, `optimization_interval_seconds`, `overlay_dir`
  - `SkillSourceConfig` and `SkillsLearningConfig` dataclasses

- **Documentation:**
  - `docs/user-guide/skills.md` — comprehensive user guide
  - `docs/architecture/skills.md` — technical deep-dive
  - `docs/tutorials/skills-workflow.md` — end-to-end tutorial
  - `docs/getting-started/configuration.md` — expanded with skills config sections
  - `CLAUDE.md` — updated architecture section

### Examples & Tutorials

- `examples/grandpa/spec_search_quickstart.py` — runnable end-to-end
  LLM-guided spec search session.
- `docs/user-guide/llm-guided-spec-search.md` — paper-aligned user guide.
- `docs/architecture/learning.md` — Learning primitive deep-dive covering
  routing, spec search, optimizers, and the orchestrator.
- `docs/tutorials/` — code-companion, deep-research, messaging-hub,
  scheduled-ops, and skills-workflow walkthroughs.
- `src/grandpa/brain/agents/hybrid/registry/*.toml` — 35-cell registry of
  paradigm × benchmark × model experiments.

### Migration from 0.x

- **`learning/distillation/` is now `learning/spec_search/`.** The
  subsystem was renamed to match the LLM-guided spec search semantics
  documented in the companion paper. Update any imports
  (`from grandpa.brain.learning.distillation.*` →
  `from grandpa.brain.learning.spec_search.*`). The `Grandpa distillation`
  CLI command is removed; use `spec_search`-prefixed config keys instead.
- **`_third_party.toml` no longer ships default paths.** Set
  `HERMES_AGENT_PATH` and `OPENCLAW_PATH` env vars to point at your
  local checkouts before running the framework-comparison harness;
  missing or empty paths now raise `ThirdPartyNotFoundError` with an
  actionable hint.
- **Engine `generate_full` return shape extended.**
  `GrandpaAgentBackend.generate_full` and `GrandpaDirectBackend.generate_full`
  now return the spec §6.2 extended fields (`energy_joules`,
  `peak_power_w`, `tool_calls`, `turn_count`, `framework`,
  `framework_commit`, `error`). Existing callers that didn't read these
  fields are unaffected; new callers can rely on cross-framework parity.

### Fixed

- **Trace metadata flow** — `ToolResult.metadata` now propagates through `TOOL_CALL_END` event to `TraceStep.metadata` (was silently dropped at the event-bus boundary).
- **TaintSet JSON serialization** — `ToolExecutor._json_safe_metadata()` filters non-JSON-serializable values (like `TaintSet`) from event payloads before they reach `TraceStore`.
- **Non-dict YAML frontmatter** — source resolvers handle `yaml.safe_load()` returning a string instead of a dict (discovered on real OpenClaw imports).
- **OpenClaw category/name queries** — `Grandpa skill install openclaw:owner/slug` now correctly splits into category + name match.
- **SkillDiscovery trace compatibility** — `_extract_tool_sequence` reads from `step.input["tool"]` (the actual `TraceStep` format), not the nonexistent `step.tool_name` attribute.
- **LearningOrchestrator skill trigger** — `_maybe_optimize_skills` runs BEFORE the SFT-data short-circuit (skills are tagged via trace metadata, not mined as SFT pairs).
- **PinchBenchScorer constructor** — `SkillBenchmarkRunner` constructs `PinchBenchScorer(judge_backend, model)` instead of no-args.
- **EvalRunner results access** — reads per-task data from `eval_runner.results` property, not nonexistent `summary.results`.
