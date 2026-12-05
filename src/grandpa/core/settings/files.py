"""Reading, checking, repairing and writing ``config.toml``.

:func:`load_config` starts from the defaults in
:mod:`grandpa.core.settings.sections`, then lays the file's values on top.
A file that cannot be parsed is moved aside (``config.toml.corrupt-<time>``)
and replaced with a small working one, and the person is told once. Tables
and keys Grandpa no longer reads are ignored; the few that used to look like
security switches produce a warning so nobody believes they still work.
"""

from __future__ import annotations

import functools
import os
import tempfile
import typing
from dataclasses import fields, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib  # type: ignore[no-redef]

from grandpa.core.settings import sections
from grandpa.core.settings.hardware import (
    HardwareInfo,
    detect_hardware,
    recommend_engine,
    recommend_model,
)
from grandpa.core.settings.sections import (
    TABLES,
    TOP_LEVEL_KEYS,
    GrandpaConfig,
    GrandpaVoiceConfig,
    OllamaEngineConfig,
    SecurityConfig,
    ServerConfig,
)

DEFAULT_CONFIG_DIR = Path(
    os.environ.get("GRANDPA_HOME", Path.home() / ".grandpa")
).expanduser()
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.toml"

CONFIG_RECOVERY_MESSAGE = (
    "Configuration was invalid and was backed up. Safe defaults were loaded."
)
CONFIG_RECOVERY_FAILED_MESSAGE = (
    "Configuration was invalid but could not be backed up. "
    "Safe defaults were loaded for this session."
)

REMOVED_CONFIG_KEYS: Dict[str, str] = {
    "security.enforce_tool_confirmation": (
        "confirmation is decided per action by the action catalogue"
    ),
    "security.merkle_audit": "the audit log has no Merkle mode",
    "security.signing_key_path": "skills are not signed with a key file",
    "security.ssrf_protection": "there is no switch for it",
    "security.rate_limit_enabled": "nothing reads a rate limit",
    "security.rate_limit_rpm": "nothing reads a rate limit",
    "security.rate_limit_burst": "nothing reads a rate limit",
    "security.local_engine_bypass": "nothing reads it",
    "security.local_tool_bypass": "nothing reads it",
    "security.vault_key_path": "the vault keeps its key in the secret store",
}
"""Settings that once looked like security switches but did nothing. Loading
a file that still sets one queues a warning instead of ignoring it quietly."""

_pending_notices: List[str] = []


def consume_config_recovery_warnings() -> List[str]:
    """Notices from the last load (repairs, removed keys); clears them."""
    notices = list(_pending_notices)
    _pending_notices.clear()
    return notices


def _current(name: str) -> Path:
    """The folder/file as :mod:`grandpa.core.config` holds it now, so a test
    or tool that points ``grandpa.core.config.DEFAULT_CONFIG_DIR`` elsewhere
    is obeyed here too."""
    import grandpa.core.config as facade

    return Path(getattr(facade, name, globals()[name]))


def _ensure_config_dir() -> Path:
    from grandpa.core.security.protect import private_dir

    return private_dir(_current("DEFAULT_CONFIG_DIR"))


def _config_file(path: Optional[Path]) -> Path:
    if path is not None:
        return Path(path)
    if os.environ.get("GRANDPA_CONFIG"):
        return Path(os.environ["GRANDPA_CONFIG"]).expanduser().resolve()
    return _current("DEFAULT_CONFIG_PATH")


# --- repairing a broken file ---------------------------------------------------


def _backup_name(path: Path, marker: str = "corrupt") -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.{marker}-{stamp}")
    n = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.{marker}-{stamp}-{n}")
        n += 1
    return candidate


def _atomic_write_text(path: Path, content: str) -> None:
    """Write via a temporary file in the same folder, then swap it in."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temp = Path(temp_name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def _recover_invalid_config(path: Path, hw: HardwareInfo, engine: str) -> Path:
    """Move the broken file aside and write a minimal working one."""
    backup = _backup_name(path)
    os.replace(path, backup)
    try:
        _atomic_write_text(path, generate_minimal_toml(hw, engine))
    except Exception:
        if not path.exists() and backup.exists():
            os.replace(backup, path)
        raise
    _pending_notices.append(CONFIG_RECOVERY_MESSAGE)
    return backup


# --- checking values -------------------------------------------------------------


def validate_ollama_num_ctx(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("engine.ollama.num_ctx must be an integer")
    if not 256 <= value <= 262_144:
        raise ValueError("engine.ollama.num_ctx must be between 256 and 262144")
    return value


_VOICE_RANGES: Dict[str, tuple[float, float]] = {
    "pitch_semitones": (-4.0, 2.0),
    "character_speed": (0.75, 1.25),
    "target_lufs": (-24.0, -10.0),
    "true_peak_db": (-6.0, -0.1),
    "cfg_strength": (0.0, 10.0),
}
_VOICE_EQ_PROFILES = frozenset(
    {
        "grandpa_balanced",
        "grandpa_deep",
        "grandpa_balanced_clear",
        "grandpa_deep_clear",
        "grandpa_clarity",
        "grandpa_presence",
        "none",
        "flat",
    }
)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_grandpa_voice_setting(key: str, value: Any) -> Any:
    """Keep the cloned-voice settings inside the ranges the F5 service handles."""
    where = f"grandpa_voice.{key}"
    if key in {"nfe_step", "cpu_threads"}:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"{where} must be an integer")
        if not 1 <= value <= 64:
            raise ValueError(f"{where} must be between 1 and 64")
    elif key in _VOICE_RANGES:
        if not _is_number(value):
            raise ValueError(f"{where} must be a number")
        value = float(value)
        low, high = _VOICE_RANGES[key]
        if not low <= value <= high:
            raise ValueError(f"{where} must be between {low} and {high}")
    elif key in {"character_voice", "compression"}:
        if not isinstance(value, bool):
            raise ValueError(f"{where} must be a boolean")
    elif key == "eq_profile" and value not in _VOICE_EQ_PROFILES:
        raise ValueError(f"{where} is not supported")
    return value


def _field_type(cls: type, name: str) -> Any:
    hints = typing.get_type_hints(cls, vars(sections))
    return hints[name]


def validate_config_key(dotted_key: str) -> type:
    """Type of the setting at ``dotted_key``; :class:`ValueError` if there is
    no such setting. ``hardware`` is detected, so it cannot be set."""
    parts = dotted_key.split(".")
    if len(parts) < 2:
        raise ValueError(
            f"Config key must have at least two segments (e.g. engine.default), got: {dotted_key!r}"
        )
    if parts[0] not in TABLES:
        raise ValueError(
            f"Unknown config key: {dotted_key!r} (valid top-level sections: {sorted(TABLES)})"
        )
    current: type = GrandpaConfig
    for depth, part in enumerate(parts):
        names = {f.name for f in fields(current)}
        if part not in names:
            here = ".".join(parts[: depth + 1])
            raise ValueError(
                f"Unknown config key: {dotted_key!r} "
                f"(no field {part!r} at {here}; valid fields: {sorted(names)})"
            )
        kind = _field_type(current, part)
        if depth == len(parts) - 1:
            if is_dataclass(kind):
                raise ValueError(
                    f"Unknown config key: {dotted_key!r} (it is a section; name one of its settings)"
                )
            return kind
        if not is_dataclass(kind):
            here = ".".join(parts[: depth + 1])
            raise ValueError(
                f"Unknown config key: {dotted_key!r} ({here} is a setting, not a section)"
            )
        current = kind
    raise ValueError(f"Unknown config key: {dotted_key!r}")  # pragma: no cover


# --- applying the file ---------------------------------------------------------


def _is_text_field(target: Any, key: str) -> bool:
    declared = getattr(target, "__dataclass_fields__", {}).get(key)
    if declared is None:
        return True
    return declared.type in ("str", str)


def _apply_table(target: Any, table: Dict[str, Any]) -> None:
    """Copy the table's values onto ``target``; unknown keys are skipped."""
    for key, value in table.items():
        if not hasattr(target, key):
            continue
        current = getattr(target, key)
        if isinstance(value, dict):
            if is_dataclass(current):
                _apply_table(current, value)
            else:
                setattr(target, key, value)
            continue
        if isinstance(target, OllamaEngineConfig) and key == "num_ctx":
            value = validate_ollama_num_ctx(value)
        if isinstance(target, GrandpaVoiceConfig):
            value = validate_grandpa_voice_setting(key, value)
        if isinstance(value, list) and _is_text_field(target, key):
            value = ",".join(str(item) for item in value)
        setattr(target, key, value)


def _move_old_keys(data: Dict[str, Any]) -> None:
    """Read settings written under their old names."""
    agent = data.get("agent")
    if isinstance(agent, dict):
        intelligence = data.setdefault("intelligence", {})
        for key in ("temperature", "max_tokens"):
            if key in agent:
                intelligence.setdefault(key, agent.pop(key))
    for holder in (data.get("memory"), (data.get("tools") or {}).get("storage")):
        if isinstance(holder, dict) and "context_injection" in holder:
            data.setdefault("agent", {}).setdefault(
                "context_from_memory", holder.pop("context_injection")
            )
    legacy = data.get("profile")
    user = data.get("user") if isinstance(data.get("user"), dict) else {}
    if isinstance(legacy, dict):
        target = data.setdefault("user", {})
        if "username" not in user and legacy.get("display_name"):
            target["username"] = str(legacy["display_name"])
        if "title" not in user and legacy.get("title") is not None:
            target["title"] = str(legacy["title"])


def _warn_removed(data: Dict[str, Any]) -> None:
    for dotted, reason in REMOVED_CONFIG_KEYS.items():
        table, _, key = dotted.partition(".")
        values = data.get(table)
        if isinstance(values, dict) and key in values:
            _pending_notices.append(
                f"Ignoring removed config key '{dotted}' — {reason}. "
                "Delete it from config.toml to silence this warning."
            )


_PROFILE_HOSTS: Dict[str, str] = {
    "personal": "127.0.0.1",
    "shared": "127.0.0.1",
    "server": "0.0.0.0",  # noqa: S104 - the point of the "server" profile
}


def apply_security_profile(
    security_cfg: SecurityConfig,
    server_cfg: Optional[ServerConfig],
    *,
    overrides: Optional[set[str]] = None,
) -> None:
    """Set ``server.host`` from ``security.profile`` unless the file set it."""
    profile = security_cfg.profile
    if not profile:
        return
    if profile not in _PROFILE_HOSTS:
        raise ValueError(
            f"Unknown security profile '{profile}'. Valid profiles: {', '.join(_PROFILE_HOSTS)}"
        )
    if server_cfg is not None and "host" not in (overrides or set()):
        server_cfg.host = _PROFILE_HOSTS[profile]


def _read(path: Path, cfg: GrandpaConfig) -> Dict[str, Any]:
    try:
        raw = path.read_bytes()
        if not raw.strip():
            raise ValueError("Configuration file is empty")
        return tomllib.loads(raw.decode("utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, ValueError):
        try:
            _recover_invalid_config(path, cfg.hardware, cfg.engine.default)
        except OSError:
            _pending_notices.append(CONFIG_RECOVERY_FAILED_MESSAGE)
        return {}


@functools.lru_cache(maxsize=1)
def load_config(path: Optional[Path] = None) -> GrandpaConfig:
    """Defaults for this machine, then the file's values on top.

    The file is ``path``, else ``$GRANDPA_CONFIG``, else
    ``~/.grandpa/config.toml``. Cached: call ``load_config.cache_clear()``
    after writing the file.
    """
    _ensure_config_dir()
    hw = detect_hardware()
    cfg = GrandpaConfig(hardware=hw)
    cfg.engine.default = recommend_engine(hw)

    config_path = _config_file(path)
    data: Dict[str, Any] = _read(config_path, cfg) if config_path.exists() else {}
    _move_old_keys(data)
    _warn_removed(data)
    for table in TABLES:
        if isinstance(data.get(table), dict):
            _apply_table(getattr(cfg, table), data[table])
    for key in TOP_LEVEL_KEYS:
        if key in data:
            setattr(cfg, key, data[key])

    server_table = data.get("server") if isinstance(data.get("server"), dict) else {}
    apply_security_profile(cfg.security, cfg.server, overrides=set(server_table))
    return cfg


# --- writing a new file ----------------------------------------------------------


def _hardware_line(hw: HardwareInfo) -> str:
    line = f"# Hardware: {hw.cpu_brand} ({hw.cpu_count} cores, {hw.ram_gb} GB RAM)"
    if hw.gpu:
        line += f"\n# GPU: {hw.gpu.name} ({hw.gpu.vram_gb} GB VRAM)"
    return line


def generate_minimal_toml(
    hw: HardwareInfo, engine: Optional[str] = None, *, host: Optional[str] = None
) -> str:
    """The short config written by ``grandpa init`` and by a repair."""
    engine = engine or recommend_engine(hw)
    host_line = f'host = "{host}"' if host else '# host = "http://localhost:11434"'
    return f"""\
# Grandpa configuration
{_hardware_line(hw)}
# Every setting: grandpa init --full

[user]
username = "Username"
onboarding_completed = false

[engine]
default = "{engine}"

[engine.{engine}]
{host_line}

[intelligence]
default_model = "{recommend_model(hw, engine)}"

[security]
# personal: only this PC can reach Grandpa's server
profile = "personal"
"""


def generate_default_toml(
    hw: HardwareInfo, engine: Optional[str] = None, *, host: Optional[str] = None
) -> str:
    """The full config (``grandpa init --full``), every table with its defaults."""
    model = recommend_model(hw, "ollama")
    return f"""\
# Grandpa configuration (grandpa init --full)
{_hardware_line(hw)}

[user]
username = "Username"
onboarding_completed = false

[engine]
default = "ollama"

[engine.ollama]
host = "{host or "http://127.0.0.1:11434"}"
num_ctx = 8192

[intelligence]
default_model = "{model}"
temperature = 0.7
max_tokens = 1024

[agent]
max_turns = 10
context_from_memory = true

[tools]
chat_tool_loop = true
workspace = ""

[tools.browser]
trusted_domains = ""

[server]
host = "127.0.0.1"
port = 8000
device_llm = false

[security]
profile = "personal"

[scheduler]
enabled = false
poll_interval = 60

[voice]
live_microphone = true

[speech]
backend = "auto"
model = "base.en"
device = "auto"
compute_type = "auto"

[tts]
backend = "pyttsx3"
enabled = true
"""


__all__ = [
    "CONFIG_RECOVERY_FAILED_MESSAGE",
    "CONFIG_RECOVERY_MESSAGE",
    "DEFAULT_CONFIG_DIR",
    "DEFAULT_CONFIG_PATH",
    "REMOVED_CONFIG_KEYS",
    "apply_security_profile",
    "consume_config_recovery_warnings",
    "generate_default_toml",
    "generate_minimal_toml",
    "load_config",
    "validate_config_key",
    "validate_grandpa_voice_setting",
    "validate_ollama_num_ctx",
]
