"""SkillManager — coordinates skill discovery, catalog, tool wrapping, and execution."""

from __future__ import annotations

import html
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, Dict, List, Optional

from grandpa.actions.tools._stubs import BaseTool, ToolExecutor
from grandpa.platform.core.events import EventBus
from grandpa.skills.runtime import provenance
from grandpa.skills.runtime.dependency import validate_dependencies
from grandpa.skills.runtime.executor import SkillExecutor, SkillResult
from grandpa.skills.runtime.loader import discover_skills
from grandpa.skills.runtime.tool_adapter import SkillTool
from grandpa.skills.runtime.types import SkillManifest

logger = logging.getLogger(__name__)


class SkillManager:
    """Coordinate skill discovery, resolution, catalog generation, and execution.

    Parameters
    ----------
    bus:
        Event bus for publishing lifecycle events.
    capability_policy:
        Optional capability policy passed through to tool executors.
    """

    def __init__(
        self,
        bus: EventBus,
        *,
        capability_policy: Optional[Any] = None,
    ) -> None:
        self._bus = bus
        self._capability_policy = capability_policy
        self._skills: Dict[str, SkillManifest] = {}
        self.skipped: List[str] = []
        """Why each manifest that did not load was left alone."""
        self._tool_executor: Optional[ToolExecutor] = None

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------

    def discover(
        self,
        paths: Optional[List[Path]] = None,
        *,
        confirm: Optional[Callable[[str, str], bool]] = None,
    ) -> None:
        """Scan directories in order and register skills.

        First-seen name wins (workspace path listed first = highest precedence).
        After loading, the full dependency graph is validated.

        A manifest is deferred execution -- its steps name tools, and they run
        when the skill is next invoked, not now -- so one that does not say a
        person wrote it is not loaded unless ``confirm`` agrees. Callers that
        cannot ask, which is most of them, simply do not get those skills; the
        reason is recorded in :attr:`skipped` and logged.

        Parameters
        ----------
        paths:
            Directories to scan. If *None* or empty, no skills are loaded.
        confirm:
            Asked before loading a manifest with no provenance, or one written
            by a model or an agent.
        """
        if paths:
            for directory in paths:
                manifests = discover_skills(directory)
                for manifest in manifests:
                    # First-seen wins: do not overwrite an already-registered skill
                    if manifest.name in self._skills:
                        continue
                    allowed, reason = provenance.admit(manifest, confirm)
                    if not allowed:
                        self.skipped.append(reason)
                        logger.warning("Skill not loaded: %s", reason)
                        continue
                    self._skills[manifest.name] = manifest

            # Validate the dependency graph after loading skills
            if self._skills:
                validate_dependencies(self._skills)

    # ------------------------------------------------------------------
    # Resolve / introspect
    # ------------------------------------------------------------------

    def resolve(self, name: str) -> SkillManifest:
        """Return the manifest for a skill by name.

        Raises
        ------
        KeyError
            If *name* is not registered.
        """
        if name not in self._skills:
            raise KeyError(f"Skill '{name}' not found")
        return self._skills[name]

    def skill_names(self) -> List[str]:
        """Return the names of all registered skills."""
        return list(self._skills.keys())

    # ------------------------------------------------------------------
    # Tool wrapping
    # ------------------------------------------------------------------

    def get_skill_tools(
        self, *, tool_executor: Optional[ToolExecutor] = None
    ) -> List[BaseTool]:
        """Wrap each registered skill as a :class:`SkillTool` (a :class:`BaseTool`).

        Parameters
        ----------
        tool_executor:
            Tool executor to use when running skill pipelines.  Falls back to
            the one set via :meth:`set_tool_executor` if not provided here.

        Returns
        -------
        list[BaseTool]
            One :class:`SkillTool` per registered skill.
        """
        executor = tool_executor or self._tool_executor
        tools: List[BaseTool] = []

        for manifest in self._skills.values():
            real_executor = executor or _NullToolExecutor()
            skill_exec = SkillExecutor(real_executor, bus=self._bus)

            # Wire sub-skill resolver so nested skill_name steps can delegate back
            skill_exec.set_skill_resolver(self._make_resolver())

            skill_tool = SkillTool(manifest, skill_exec, skill_manager=self)
            tools.append(skill_tool)

        return tools

    def _make_resolver(self):
        """Return a resolver callback that delegates sub-skill execution."""

        def _resolver(name: str, context: Dict[str, Any]) -> SkillResult:
            manifest = self.resolve(name)
            skill_exec = SkillExecutor(
                self._tool_executor or _NullToolExecutor(),
                bus=self._bus,
            )
            skill_exec.set_skill_resolver(_resolver)
            return skill_exec.run(manifest, initial_context=context)

        return _resolver

    # ------------------------------------------------------------------
    # Catalog
    # ------------------------------------------------------------------

    def get_catalog_xml(self) -> str:
        """Generate an ``<available_skills>`` XML catalog.

        Skills with ``disable_model_invocation=True`` are excluded so that
        internal or automation-only skills are not surfaced to the model.
        """
        lines: List[str] = ["<available_skills>"]

        for manifest in self._skills.values():
            if manifest.disable_model_invocation:
                continue
            escaped_name = html.escape(manifest.name)
            escaped_desc = html.escape(manifest.description or manifest.name)
            lines.append(
                f"  <skill name={escaped_name!r} description={escaped_desc!r} />"
            )

        lines.append("</available_skills>")
        return "\n".join(lines)

    def get_few_shot_examples(self) -> List[str]:
        """Return formatted few-shot example strings ready for system prompt.

        Pulls from ``manifest.metadata.grandpa.few_shot`` for every
        registered skill.  Returns one formatted string per example.
        """
        examples: List[str] = []
        for name, manifest in self._skills.items():
            grandpa_meta = (
                manifest.metadata.get("grandpa") or manifest.metadata.get("Grandpa", {})
                if manifest.metadata
                else {}
            )
            few_shot = grandpa_meta.get("few_shot", []) or []
            for ex in few_shot:
                if not isinstance(ex, dict):
                    continue
                inp = str(ex.get("input", ""))
                out = str(ex.get("output", ""))
                if inp or out:
                    examples.append(f"### {name}\nInput: {inp}\nOutput: {out}")
        return examples

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def execute(
        self,
        name: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> SkillResult:
        """Resolve and execute a skill by name.

        Parameters
        ----------
        name:
            Skill name to execute.
        context:
            Initial context dict passed to the executor.

        Returns
        -------
        SkillResult
        """
        manifest = self.resolve(name)
        executor = SkillExecutor(
            self._tool_executor or _NullToolExecutor(),
            bus=self._bus,
        )
        executor.set_skill_resolver(self._make_resolver())
        return executor.run(manifest, initial_context=context)

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def set_tool_executor(self, tool_executor: ToolExecutor) -> None:
        """Attach a :class:`ToolExecutor` for running tool steps in skill pipelines."""
        self._tool_executor = tool_executor

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def find_installed_paths(
        self, name: str, *, roots: Optional[List[Path]] = None
    ) -> List[Path]:
        """Return on-disk skill directories matching ``name``.

        A directory matches when it contains ``skill.toml`` or ``SKILL.md``
        and either the directory name equals ``name`` or its parsed
        manifest's ``name`` field equals ``name``.
        """
        if roots is None:
            roots = [Path("~/.grandpa/skills/").expanduser(), Path("./skills")]

        matches: List[Path] = []
        for root in roots:
            if not root.exists():
                continue
            for candidate in root.rglob("*"):
                if not candidate.is_dir():
                    continue
                toml = candidate / "skill.toml"
                md = candidate / "SKILL.md"
                if not (toml.exists() or md.exists()):
                    continue
                if candidate.name == name:
                    matches.append(candidate)
                    continue
                # Fall back to parsed manifest name
                try:
                    from grandpa.skills.runtime.loader import load_skill_directory

                    manifest = load_skill_directory(candidate)
                    if manifest is not None and manifest.name == name:
                        matches.append(candidate)
                except Exception:
                    continue
        return matches

    def remove(self, name: str, *, roots: Optional[List[Path]] = None) -> List[Path]:
        """Remove an installed skill by name.

        Returns the list of directories that were removed.  Raises
        :class:`FileNotFoundError` when no matching skill exists on disk.
        """
        import shutil

        from grandpa.skills.runtime.bundled import is_bundled, refuse_write

        refusal = refuse_write(name)
        if refusal:
            raise PermissionError(refusal)

        paths = self.find_installed_paths(name, roots=roots)
        if not paths:
            raise FileNotFoundError(f"No installed skill named {name!r}")
        for p in paths:
            # Checked per path as well as per name: a root list could include
            # the packaged directory, and rmtree there deletes from the
            # installation itself.
            if is_bundled(p):
                raise PermissionError(refuse_write(p.stem) or f"{p} ships with Grandpa")
            shutil.rmtree(p)
        # Drop from in-memory catalog
        self._skills.pop(name, None)
        return paths


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


class _NullToolExecutor(ToolExecutor):
    """A no-op ToolExecutor used when no real executor is available.

    Allows SkillTool/SkillExecutor construction to succeed even before a
    real tool executor is wired in; any actual tool call will produce an
    error ToolResult rather than raising.
    """

    def __init__(self) -> None:
        super().__init__(tools=[], bus=None)


def builtin_tool_executor(
    *,
    interactive: bool = False,
    confirm_callback: Optional[Callable[[str], bool]] = None,
    providers: Optional[Dict[str, Any]] = None,
    unavailable: Optional[Dict[str, List[str]]] = None,
) -> ToolExecutor:
    """A :class:`ToolExecutor` holding every built-in tool a skill step can name.

    This lives here, next to the manager that consumes it, rather than in the
    caller: a skill step names a tool, so building the thing that runs those
    tools is the skills package's business. It also keeps callers -- the CLI --
    from constructing a ToolExecutor directly, which is what
    ``tests/kernel/test_direct_executor_baseline.py`` is counting.

    A tool that cannot be constructed is left out rather than raising, because
    one unbuildable tool must not make every skill unrunnable; a step naming it
    then fails with "Unknown tool", which names the problem.

    Dependencies are supplied here, through the same
    ``grandpa.actions.tools.dependencies.inject`` the system builder uses. Until they
    were, this built every tool from the registry and handed them nothing, so
    ``grandpa skill run calendar-prep`` failed at its second step with "No memory
    backend configured." and no indication that the tool had simply never been
    given one. ``unavailable`` names what could not be supplied and for which
    tool, so a caller can say so before the skill starts rather than during it.
    """
    from grandpa.actions.tools import load_builtin_tools
    from grandpa.actions.tools.dependencies import inject
    from grandpa.platform.core.registry import ToolRegistry

    load_builtin_tools()
    if providers is None:
        providers = {}
    tools: List[BaseTool] = []
    unmet: Dict[str, List[str]] = {}
    for name in sorted(ToolRegistry.keys()):
        try:
            tool = ToolRegistry.create(name)
        except Exception:  # noqa: BLE001 - an unbuildable tool cannot run anyway
            logger.debug("Skill tool %s could not be constructed", name)
            continue
        missing = inject(tool, providers)
        if missing:
            unmet[name] = missing
        tools.append(tool)
    if unavailable is not None:
        unavailable.update(unmet)
    return ToolExecutor(
        tools,
        EventBus(),
        interactive=interactive,
        confirm_callback=confirm_callback,
    )


def cli_providers() -> Dict[str, Any]:
    """How a CLI resolves what a tool declares, at most once and lazily.

    Asked for explicitly rather than applied by default, because resolving an
    inference engine means talking to Ollama. Building the executor with these on
    by default put that round trip inside every test that builds one, and took a
    suite of a thousand tests from one minute to ten. ``grandpa skill run`` wants
    them; ``skill list`` does not, and neither does a unit test.
    """
    from grandpa.actions.tools.dependencies import memoized

    def engine_and_model() -> tuple[Any, str]:
        from grandpa.brain.engine._discovery import get_engine
        from grandpa.platform.core.config import load_config

        config = load_config()
        resolved = get_engine(config, config.engine.default)
        if resolved is None:
            return None, ""
        _key, engine = resolved
        model = config.intelligence.default_model or ""
        return engine, model

    resolve_engine = memoized(engine_and_model)

    def memory_backend() -> Any:
        from grandpa.actions.tools.storage import load_storage_backends
        from grandpa.platform.core.config import load_config
        from grandpa.platform.core.registry import MemoryRegistry

        load_storage_backends()
        config = load_config()
        key = config.memory.default_backend
        if not MemoryRegistry.contains(key):
            return None
        if key == "sqlite":
            return MemoryRegistry.create(key, db_path=config.memory.db_path)
        return MemoryRegistry.create(key)

    return {
        "engine": lambda: resolve_engine()[0],
        "model": lambda: resolve_engine()[1],
        "memory_backend": memoized(memory_backend),
    }


__all__ = ["SkillManager", "builtin_tool_executor", "cli_providers"]
