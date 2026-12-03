"""Named catalogues of Grandpa's swappable parts.

A catalogue maps a short name ("ollama", "sqlite", "piper") to a class or a
value. Each catalogue below is its own class with its own private table, so
an engine name never clashes with a tool name.

    @EngineRegistry.register("ollama")
    class OllamaEngine: ...

    EngineRegistry.create("ollama", host=...)
"""

from __future__ import annotations

from typing import Any, Callable, ClassVar


class Catalogue:
    """Base for every catalogue: one table per subclass."""

    _table: ClassVar[dict[str, Any]]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls._table = {}

    @classmethod
    def _add(cls, name: str, value: Any, *, replace: bool) -> Any:
        if not replace and name in cls._table:
            raise ValueError(f"{cls.__name__} already has an entry for '{name}'")
        cls._table[name] = value
        return value

    @classmethod
    def register(cls, name: str) -> Callable[[Any], Any]:
        """Decorator form of :meth:`register_value`."""
        return lambda value: cls._add(name, value, replace=False)

    @classmethod
    def register_value(cls, name: str, value: Any) -> Any:
        return cls._add(name, value, replace=False)

    @classmethod
    def register_or_replace(cls, name: str, value: Any) -> Any:
        return cls._add(name, value, replace=True)

    @classmethod
    def get(cls, name: str) -> Any:
        if name not in cls._table:
            raise KeyError(f"{cls.__name__} does not have an entry for '{name}'")
        return cls._table[name]

    @classmethod
    def create(cls, name: str, *args: Any, **kwargs: Any) -> Any:
        """Build the entry called *name* with the given arguments."""
        value = cls.get(name)
        if not callable(value):
            raise TypeError(f"{cls.__name__} entry '{name}' is not callable")
        return value(*args, **kwargs)

    @classmethod
    def contains(cls, name: str) -> bool:
        return name in cls._table

    @classmethod
    def keys(cls) -> tuple[str, ...]:
        return tuple(cls._table)

    @classmethod
    def items(cls) -> tuple[tuple[str, Any], ...]:
        return tuple(cls._table.items())

    @classmethod
    def clear(cls) -> None:
        cls._table.clear()


#: Old name, still imported in a few places.
RegistryBase = Catalogue


def _text(value: Any) -> str:
    return str(value or "").strip().lower()


class ModelRegistry(Catalogue):
    """Model descriptions (``ModelSpec``), searchable by their fields."""

    @classmethod
    def list_models(cls) -> list[Any]:
        return list(cls._table.values())

    @classmethod
    def _where(cls, test: Callable[[Any], bool]) -> list[Any]:
        return [spec for spec in cls._table.values() if test(spec)]

    @classmethod
    def find_by_capability(cls, capability: str) -> list[Any]:
        want = _text(capability)
        return cls._where(
            lambda s: want in {_text(c) for c in getattr(s, "capabilities", ()) or ()}
        )

    @classmethod
    def find_by_family(cls, family: str) -> list[Any]:
        want = _text(family)
        return cls._where(lambda s: _text(getattr(s, "family", "")) == want)

    @classmethod
    def find_by_backend(cls, backend: str) -> list[Any]:
        want = _text(backend)
        return cls._where(
            lambda s: (
                _text(getattr(s, "backend", "")) == want
                or want in {_text(e) for e in getattr(s, "supported_engines", ()) or ()}
            )
        )

    @classmethod
    def find_by_status(cls, status: str) -> list[Any]:
        want = _text(status)
        return cls._where(lambda s: _text(getattr(s, "status", "")) == want)

    @classmethod
    def get_or_default(cls, name: str, default: Any = None) -> Any:
        return cls._table.get(name, default)

    @classmethod
    def to_dict(cls) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for name, spec in cls._table.items():
            if hasattr(spec, "to_dict"):
                out[name] = spec.to_dict()
            elif isinstance(spec, dict):
                out[name] = dict(spec)
            else:
                out[name] = {"model_id": name, "name": str(spec)}
        return out


class EngineRegistry(Catalogue):
    """Model runtimes (Ollama, cloud, the PC from the home server)."""


class MemoryRegistry(Catalogue):
    """Memory and search backends."""


class AgentRegistry(Catalogue):
    """Specialist agents."""


class ToolRegistry(Catalogue):
    """Tools the model can call."""


class RouterPolicyRegistry(Catalogue):
    """Ways of picking a model for a request."""


class LearningRegistry(Catalogue):
    """Learning policies."""


class SkillRegistry(Catalogue):
    """Skills."""


class SpeechRegistry(Catalogue):
    """Speech-to-text backends."""


class TTSRegistry(Catalogue):
    """Text-to-speech voices."""


class CompressionRegistry(Catalogue):
    """Ways of shortening long context."""


class ConnectorRegistry(Catalogue):
    """Local document sources."""


__all__ = [
    "AgentRegistry",
    "Catalogue",
    "CompressionRegistry",
    "ConnectorRegistry",
    "EngineRegistry",
    "LearningRegistry",
    "MemoryRegistry",
    "ModelRegistry",
    "RegistryBase",
    "RouterPolicyRegistry",
    "SkillRegistry",
    "SpeechRegistry",
    "TTSRegistry",
    "ToolRegistry",
]
