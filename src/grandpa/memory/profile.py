"""Local-only user profile and first-run onboarding."""

from __future__ import annotations

import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import click
import tomlkit
from rich.console import Console

from grandpa.platform.core.config import (
    DEFAULT_CONFIG_PATH,
    GrandpaConfig,
    load_config,
    recommend_engine,
    recommend_model,
)

DEFAULT_USERNAME = "Username"
LOCAL_MODE = "Local only"

TextPrompt = Callable[[str, str], str]
MAX_USERNAME_LENGTH = 40
PREFERRED_TITLES = ("Mr.", "Ms.", "Mrs.", "Mx.", "")
_KNOWN_BAD_ONBOARDING_VALUES = {
    "1",
    "n",
    "no",
    "ok",
    "okay",
    "oki",
    "true",
    "y",
    "yes",
}


@dataclass(frozen=True)
class LocalProfile:
    username: str
    title: str
    engine: str
    model: str
    memory_enabled: bool
    onboarding_completed: bool
    mode: str = LOCAL_MODE
    email: str = ""


def config_path(path: Path | None = None) -> Path:
    if path is not None:
        return Path(path)
    return Path(os.environ.get("Grandpa_CONFIG", DEFAULT_CONFIG_PATH)).expanduser()


def profile_from_config(config: GrandpaConfig) -> LocalProfile:
    return LocalProfile(
        username=_safe_username(config.user.username),
        title=validate_title(getattr(config.user, "title", "")),
        engine=config.engine.default or "ollama",
        model=config.intelligence.default_model or "Not configured",
        memory_enabled=bool(config.agent.context_from_memory),
        onboarding_completed=bool(config.user.onboarding_completed),
        email=_safe_email(getattr(config.user, "email", "")),
    )


def load_profile(path: Path | None = None) -> LocalProfile:
    return profile_from_config(load_config(config_path(path)))


def ensure_profile(
    *,
    console: Console,
    path: Path | None = None,
    config: GrandpaConfig | None = None,
    interactive: bool | None = None,
    text_prompt: TextPrompt | None = None,
    title_prompt: Callable[[str], str] | None = None,
) -> GrandpaConfig:
    """Run onboarding once, using local defaults when input is unavailable."""

    target = config_path(path)
    current = config or load_config(target)

    # A completed onboarding is not the same as a usable profile. A stored
    # display name that validate_username now refuses -- the progress bar that
    # got in before it was strict enough -- left the user greeted as
    # "Mr. vocabulary.txt: 460kB [00:00, 2.65MB/s]" with no way to discover
    # why, and the only fix anyone could name was editing config.toml by hand.
    # Re-asking is the repair, and it happens here rather than in the launcher
    # so that chat and every other ensure_profile caller gets it too.
    stored_name_is_usable = True
    try:
        validate_username(current.user.username)
    except ValueError as exc:
        stored_name_is_usable = False
        name_problem = str(exc)

    if current.user.onboarding_completed and stored_name_is_usable:
        return current
    if not stored_name_is_usable:
        console.print(
            f"[yellow]The saved display name cannot be used: {name_problem}[/yellow]"
        )
        console.print(
            "[dim]Setting it again now. You can also change it any time with "
            "[/dim][bold]grandpa profile edit[/bold][dim].[/dim]"
        )
    if interactive is None:
        interactive = bool(getattr(sys.stdin, "isatty", lambda: False)())
    if not interactive:
        console.print(
            "[dim]Onboarding is available in an interactive terminal; "
            "continuing with local defaults.[/dim]"
        )
        return current
    return configure_profile(
        console=console,
        path=target,
        config=current,
        interactive=True,
        text_prompt=text_prompt,
        title_prompt=title_prompt,
        heading="Welcome to Grandpa",
        # the first run asks only what Grandpa needs to greet you; the
        # optional email is set later with /profile edit or the app's Profile
        edit_email=False,
    )


def configure_profile(
    *,
    console: Console,
    path: Path | None = None,
    config: GrandpaConfig | None = None,
    interactive: bool = True,
    text_prompt: TextPrompt | None = None,
    title_prompt: Callable[[str], str] | None = None,
    heading: str = "Grandpa Profile",
    edit_username: bool = True,
    edit_title: bool = True,
    edit_email: bool = True,
) -> GrandpaConfig:
    """Collect and atomically persist profile-owned identity fields."""

    target = config_path(path)
    current = config or load_config(target)
    username_default = _safe_username(current.user.username)

    if interactive:
        prompt_text = text_prompt or _click_text_prompt
        console.print(f"[bold #ffc448]{heading}[/bold #ffc448]")
        console.print(
            "[dim]Your profile stays on this computer. No account is required.[/dim]"
        )
        username = (
            _prompt_username(console, prompt_text, username_default)
            if edit_username
            else username_default
        )
        title = (
            validate_title((title_prompt or _click_title_prompt)(current.user.title))
            if edit_title
            else validate_title(current.user.title)
        )
        email = (
            _prompt_email(console, prompt_text, _safe_email(current.user.email))
            if edit_email
            else _safe_email(current.user.email)
        )
    else:
        return current

    atomic_update_profile(
        target,
        username=username,
        title=title,
        email=email,
        onboarding_completed=True,
    )
    load_config.cache_clear()
    updated = load_config(target)
    if interactive:
        console.print("[green]Local profile saved.[/green]")
        console.print()
    return updated


def reset_profile(
    *,
    path: Path | None = None,
    confirmed: bool = False,
) -> bool:
    if not confirmed:
        return False
    target = config_path(path)
    atomic_update_profile(target, onboarding_completed=False)
    load_config.cache_clear()
    return True


def repair_runtime_configuration(
    config: GrandpaConfig,
    *,
    resolved_engine: str,
    available_models: list[str] | tuple[str, ...] = (),
    path: Path | None = None,
) -> GrandpaConfig:
    """Repair values plausibly written by the retired free-form onboarding.

    The repair is intentionally narrow. It never downloads a model and leaves
    legitimate custom runtime settings untouched.
    """

    if not config.user.onboarding_completed:
        return config

    configured_engine = str(config.engine.default or "").strip()
    configured_model = str(config.intelligence.default_model or "").strip()
    try:
        from grandpa.platform.core.registry import EngineRegistry

        known_engines = set(EngineRegistry.keys())
    except Exception:
        known_engines = set()
    if resolved_engine:
        known_engines.add(resolved_engine)
    engine_is_bad = _is_bad_onboarding_value(configured_engine) or bool(
        configured_engine and known_engines and configured_engine not in known_engines
    )
    installed_models = {
        str(model).strip() for model in available_models if str(model).strip()
    }
    model_is_bad = _is_bad_onboarding_value(configured_model) or bool(
        engine_is_bad
        and configured_model
        and installed_models
        and configured_model not in installed_models
    )
    from grandpa.brain.intelligence.grandpa_models import canonical_installed_tag

    canonical_model = canonical_installed_tag(configured_model, available_models)
    model_needs_migration = bool(
        canonical_model and canonical_model != configured_model
    )
    if not engine_is_bad and not model_is_bad and not model_needs_migration:
        return config

    updates: dict[str, object] = {}
    if engine_is_bad:
        updates["engine"] = resolved_engine or recommend_engine(config.hardware)
    if model_is_bad:
        updates["model"] = _select_repair_model(
            config,
            resolved_engine=resolved_engine,
            available_models=available_models,
        )
    elif model_needs_migration:
        updates["model"] = canonical_model

    atomic_update_profile(config_path(path), **updates)
    load_config.cache_clear()
    return load_config(config_path(path))


def atomic_update_profile(path: Path, **values: object) -> None:
    """Update profile-owned TOML keys with an atomic same-directory replace."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        document = tomlkit.parse(target.read_text(encoding="utf-8"))
    else:
        document = tomlkit.document()

    mapping = {
        "username": ("user", "username"),
        "title": ("user", "title"),
        "email": ("user", "email"),
        "onboarding_completed": ("user", "onboarding_completed"),
        "engine": ("engine", "default"),
        "model": ("intelligence", "default_model"),
        "memory_enabled": ("agent", "context_from_memory"),
    }
    for name, value in values.items():
        section_name, key = mapping[name]
        if section_name not in document:
            document.add(section_name, tomlkit.table())
        document[section_name][key] = value

    fd, temporary_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(tomlkit.dumps(document))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def format_profile(profile: LocalProfile) -> str:
    memory = "Enabled" if profile.memory_enabled else "Disabled"
    return (
        "Local Profile\n"
        f"Name: {profile.username}\n"
        f"Preferred title: {profile.title or 'None'}\n"
        f"Email: {profile.email or 'Not set'}\n"
        f"Mode: {profile.mode}\n"
        f"Engine: {profile.engine}\n"
        f"Model: {profile.model}\n"
        f"Memory: {memory}"
    )


def _click_text_prompt(label: str, default: str) -> str:
    # An empty default makes the answer optional (Enter skips it).
    return str(click.prompt(label, default=default, show_default=bool(default)))


#: A practical check, not RFC 5322: one @, a dot in the domain, no spaces.
_EMAIL = re.compile(r"^[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"'.]{2,}$")
MAX_EMAIL_LENGTH = 120


def validate_email(value: object) -> str:
    """An email address, or "" for none. Raises ValueError for anything else."""
    normalized = str(value or "").strip()
    if not normalized or normalized.casefold() in {"none", "skip", "-"}:
        return ""
    if any(unicodedata.category(c).startswith("C") for c in normalized):
        raise ValueError("Email cannot contain control characters.")
    if len(normalized) > MAX_EMAIL_LENGTH or not _EMAIL.match(normalized):
        raise ValueError("That doesn't look like an email address (name@example.com).")
    return normalized


def _safe_email(value: object) -> str:
    try:
        return validate_email(value)
    except ValueError:
        return ""


EMAIL_TRIES = 3


def _prompt_email(console: Console, prompt_text: TextPrompt, default: str) -> str:
    """Optional, so it never traps anyone: three wrong tries keep the old value."""
    for _ in range(EMAIL_TRIES):
        try:
            return validate_email(
                prompt_text("Email (optional, press Enter to skip)", default)
            )
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
    console.print("[dim]Email left unchanged.[/dim]")
    return default


def _click_title_prompt(current: str) -> str:
    labels = ("Mr.", "Ms.", "Mrs.", "Mx.", "No title")
    default = str(PREFERRED_TITLES.index(validate_title(current)) + 1)
    click.echo("Preferred title:")
    for index, label in enumerate(labels, start=1):
        click.echo(f"  {index}. {label}")
    selected = click.prompt(
        "Select preferred title",
        type=click.Choice(tuple(str(index) for index in range(1, 6))),
        default=default,
        show_default=True,
    )
    return PREFERRED_TITLES[int(selected) - 1]


def validate_title(value: object) -> str:
    normalized = " ".join(str(value or "").split()).strip()
    if not normalized or normalized.casefold() in {"none", "no title"}:
        return ""
    without_period = normalized.rstrip(".").casefold()
    for title in PREFERRED_TITLES[:-1]:
        if title.rstrip(".").casefold() == without_period:
            return title
    raise ValueError("Preferred title must be Mr., Ms., Mrs., Mx., or no title.")


def format_profile_display_name(profile_or_config: LocalProfile | GrandpaConfig) -> str:
    """Return the canonical formal profile name for greeting surfaces."""

    profile = (
        profile_or_config
        if isinstance(profile_or_config, LocalProfile)
        else profile_from_config(profile_or_config)
    )
    return f"{profile.title} {profile.username}".strip()


#: Punctuation a person's name can genuinely contain: hyphenated surnames,
#: apostrophes in either quoting convention, and the full stop in initials.
NAME_PUNCTUATION = frozenset("-'’.")


def validate_username(value: object) -> str:
    """Normalise a display name, or refuse it.

    This used to check only for control characters and length, and a
    huggingface_hub progress bar passed both: a real stored profile read

        username = "vocabulary.txt: 460kB [00:00, 2.65MB/s]"

    which has no control characters and is 39 of the 40 allowed. The launcher
    then greeted the user as "Mr. vocabulary.txt: 460kB [00:00, 2.65MB/s]"
    every single launch, because nothing in the chain thought it was wrong.

    A blocklist of things that look like progress bars would be endless, so
    this allows what a name is made of instead: letters, combining marks --
    required for Tamil and the other Indic scripts this product supports --
    spaces, and :data:`NAME_PUNCTUATION`. Everything else is refused, which
    takes out progress bars, paths, URLs, log lines and JSON in one rule
    rather than five patterns.

    Digits are allowed. The first version of this rule refused them, on the
    grounds that every machine-generated value contained one -- but so does
    "user2", and the junk those values are really made of (``:`` ``/`` ``[``
    ``%`` ``|`` ``{``) is already refused on its own. Digits were never the
    signal, so requiring their absence cost a legal name and bought nothing.

    The known limit of that choice, measured: ``"INFO 2026-11-03 started"``
    now passes, because it is letters, digits, spaces and a hyphen and nothing
    else. A log line that happens to carry no punctuation is indistinguishable
    from a name by character class, and separating them would need pattern
    matching on content -- which is the endless-blocklist this rule exists to
    avoid. A value like that is wrong but harmless: it is a label on a
    greeting, and ``grandpa profile edit`` changes it.
    """
    raw = str(value or "")
    if any(unicodedata.category(character).startswith("C") for character in raw):
        raise ValueError("Display name cannot contain control characters.")
    normalized = " ".join(raw.split()).strip()
    if not normalized:
        raise ValueError("Display name cannot be empty.")
    if len(normalized) > MAX_USERNAME_LENGTH:
        raise ValueError(
            f"Display name must be {MAX_USERNAME_LENGTH} characters or fewer."
        )

    rejected = sorted(
        {
            character
            for character in normalized
            if character != " "
            and character not in NAME_PUNCTUATION
            # Nd: decimal digits. See the docstring -- they are legal in a
            # name and were never what distinguished machine output.
            and not unicodedata.category(character).startswith(("L", "M", "Nd"))
        }
    )
    if rejected:
        shown = " ".join(repr(character) for character in rejected[:6])
        raise ValueError(
            f"Display name cannot contain {shown}. A name is letters, spaces, "
            "and - ' . only -- that value looks like machine output rather "
            "than a name."
        )
    if not any(
        unicodedata.category(character).startswith("L") for character in normalized
    ):
        raise ValueError("Display name must contain at least one letter.")
    return normalized


def _safe_username(value: object) -> str:
    try:
        return validate_username(value)
    except ValueError:
        return DEFAULT_USERNAME


def _prompt_username(
    console: Console,
    prompt_text: TextPrompt,
    default: str,
) -> str:
    while True:
        try:
            return validate_username(prompt_text("Display name", default))
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")


def _is_bad_onboarding_value(value: str) -> bool:
    return value.casefold() in _KNOWN_BAD_ONBOARDING_VALUES


def _select_repair_model(
    config: GrandpaConfig,
    *,
    resolved_engine: str,
    available_models: list[str] | tuple[str, ...],
) -> str:
    installed = [str(model).strip() for model in available_models if str(model).strip()]
    fallback = str(config.intelligence.fallback_model or "").strip()
    recommended = recommend_model(config.hardware, resolved_engine)
    from grandpa.brain.intelligence.grandpa_models import DEFAULT_MODEL_TAG

    for candidate in (fallback, DEFAULT_MODEL_TAG, "grandpa-fast:latest", recommended):
        if candidate and candidate in installed:
            return candidate
    if installed:
        return installed[0]
    if fallback and not _is_bad_onboarding_value(fallback):
        return fallback
    return recommended


__all__ = [
    "LOCAL_MODE",
    "LocalProfile",
    "atomic_update_profile",
    "config_path",
    "configure_profile",
    "ensure_profile",
    "format_profile",
    "format_profile_display_name",
    "load_profile",
    "profile_from_config",
    "reset_profile",
    "repair_runtime_configuration",
    "validate_email",
    "validate_username",
    "validate_title",
]
