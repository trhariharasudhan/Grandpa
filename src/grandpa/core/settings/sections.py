"""Every setting Grandpa reads, one dataclass per ``config.toml`` table.

``grandpa config set <table>.<key> <value>`` accepts exactly the fields
declared here, so a setting that is not declared cannot be written, and one
that is declared must be read somewhere. Defaults are what a fresh install
gets.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from grandpa.core.settings.hardware import BRAIN_MODEL, HardwareInfo

# --- [engine] ---------------------------------------------------------------


@dataclass(slots=True)
class OllamaEngineConfig:
    """``[engine.ollama]``"""

    host: str = ""
    """Empty means ``http://localhost:11434``."""
    num_ctx: int = 8192
    keep_alive: str = ""
    """How long Ollama keeps the model loaded after a reply. Empty means the
    adapter's 30 minutes; Ollama's own 5 minutes made every pause to think
    cost a full cold start."""
    timeout: float = 0.0
    """Seconds to wait for one reply; 0 uses the adapter's measured default.
    Connecting has its own short timeout, so a dead server is still noticed
    quickly."""


@dataclass(slots=True)
class NativeEngineConfig:
    """``[engine.native]``: GGUF files run in-process through llama.cpp."""

    models_dir: str = ""
    n_threads: int = 0
    n_gpu_layers: int = 0
    n_ctx: int = 8192
    use_mmap: bool = True
    use_mlock: bool = False
    verbose: bool = False


@dataclass
class EngineConfig:
    """``[engine]``"""

    default: str = "ollama"
    ollama: OllamaEngineConfig = field(default_factory=OllamaEngineConfig)
    native: NativeEngineConfig = field(default_factory=NativeEngineConfig)

    @property
    def ollama_host(self) -> str:
        """Old spelling of ``engine.ollama.host``."""
        return self.ollama.host

    @ollama_host.setter
    def ollama_host(self, value: str) -> None:
        self.ollama.host = value


# --- [intelligence] ---------------------------------------------------------


@dataclass(slots=True)
class IntelligenceConfig:
    """``[intelligence]``: which model answers, and how."""

    default_model: str = BRAIN_MODEL
    fallback_model: str = ""
    preferred_engine: str = ""
    temperature: float = 0.7
    max_tokens: int = 1024


# --- [agent] ----------------------------------------------------------------


@dataclass
class AgentConfig:
    """``[agent]``"""

    default_agent: str = "simple"
    max_turns: int = 10
    tools: str = ""
    """Comma-separated action names offered to the model; empty means all."""
    context_from_memory: bool = True
    """Add matching personal-memory notes to the prompt."""

    @property
    def default_tools(self) -> str:
        """Old spelling of ``agent.tools``."""
        return self.tools

    @default_tools.setter
    def default_tools(self, value: str) -> None:
        self.tools = value


# --- [tools] ----------------------------------------------------------------


@dataclass(slots=True)
class BrowserConfig:
    """``[tools.browser]``"""

    trusted_domains: str = ""
    """Sites opened without asking, comma-separated (a TOML list works too).
    ``python.org`` also covers ``docs.python.org``. Empty: always ask."""


@dataclass(slots=True)
class ToolsConfig:
    """``[tools]``"""

    browser: BrowserConfig = field(default_factory=BrowserConfig)
    chat_tool_loop: bool = True
    """Free text in ``grandpa chat`` may become actions (risky ones still ask).
    ``false`` makes chat talk only."""
    workspace: str = ""
    """One extra folder file search may read, besides your own folders."""


# --- [server] ---------------------------------------------------------------


@dataclass(slots=True)
class ServerAuthConfig:
    """``[server.auth]``"""

    api_key: str = ""
    """Written on first ``grandpa serve`` when the secret store is not
    available; normally the key lives in the secret store instead."""


@dataclass(slots=True)
class ServerConfig:
    """``[server]``: the local API (``grandpa serve``)."""

    host: str = "127.0.0.1"
    port: int = 8000
    model: str = ""
    cors_origins: list = field(default_factory=list)
    auth: ServerAuthConfig = field(default_factory=ServerAuthConfig)
    device_llm: bool = False
    """Let paired devices (the home server) borrow this PC's model: text in,
    text out, no actions. Off until turned on at the PC."""


@dataclass(slots=True)
class SecurityConfig:
    """``[security]``"""

    profile: str = ""
    """``personal`` or ``shared`` keep the API on this PC; ``server`` listens
    on the network (``0.0.0.0``). Empty changes nothing."""


@dataclass(slots=True)
class SchedulerConfig:
    """``[scheduler]``: the background loop that delivers reminders and
    scheduled tasks. Off by default on purpose: ``grandpa reminders`` says how
    to turn it on, and nothing is lost while it is off."""

    enabled: bool = False
    poll_interval: int = 60


# --- voice ------------------------------------------------------------------


@dataclass(slots=True)
class VoiceConfig:
    """``[voice]``. The voice code also reads these keys straight from the
    file; declaring them here is what lets ``config set voice.*`` write them."""

    vocabulary: str = ""
    """Names, apps and places the recogniser should expect (comma-separated or
    a TOML list). ``GRANDPA_VOICE_VOCABULARY`` overrides it."""
    vocabulary_replaces_defaults: bool = False
    live_microphone: bool = True
    """Keep the microphone open while the orb runs, so the first word after
    the push-to-talk key is not cut off (opening a stream took up to 392 ms).
    Windows shows the microphone-in-use icon the whole time."""
    preferred_microphone: str = ""


@dataclass(slots=True)
class SpeechConfig:
    """``[speech]``: speech to text."""

    backend: str = "auto"
    model: str = "base.en"
    """English-only base model: on 120 noisy test clips it made 25% fewer
    word errors than multilingual ``base`` in less than half the time. A
    non-English language switches back to the multilingual model."""
    language: str = ""
    device: str = "auto"
    compute_type: str = "auto"


DEFAULT_TTS_BACKEND = "pyttsx3"
"""Windows' built-in SAPI voices: nothing to download. ``grandpa doctor`` and
``grandpa voice`` both read this, so they agree on what speaks."""


@dataclass(slots=True)
class TTSConfig:
    """``[tts]``: text to speech."""

    backend: str = DEFAULT_TTS_BACKEND
    enabled: bool = True


@dataclass(slots=True)
class GrandpaVoiceConfig:
    """``[grandpa_voice]``: Grandpa's own cloned voice (local F5 service)."""

    engine: str = "f5"
    device: str = "cpu"
    voice_id: str = "grandpa"
    reference_audio: str = ""
    reference_text: str = ""
    service_url: str = "http://127.0.0.1:8765"
    synthesis_timeout_seconds: float = 600.0
    nfe_step: int = 8
    cpu_threads: int = 4
    cfg_strength: float = 0.0
    character_voice: bool = True
    pitch_semitones: float = -2.0
    character_speed: float = 0.92
    target_lufs: float = -14.5
    true_peak_db: float = -1.0
    compression: bool = True
    eq_profile: str = "grandpa_deep_clear"


# --- [user] -----------------------------------------------------------------


@dataclass(slots=True)
class UserConfig:
    """``[user]``: how Grandpa addresses you. Stays in this file."""

    username: str = "Username"
    title: str = ""
    email: str = ""
    onboarding_completed: bool = False


# --- the whole file -----------------------------------------------------------


@dataclass
class GrandpaConfig:
    """Everything in ``config.toml``, plus the detected hardware."""

    installed_at: str = ""
    installer_version: str = ""
    fullscreen: bool = True
    last_used_mode: str = ""
    hardware: HardwareInfo = field(default_factory=HardwareInfo)
    engine: EngineConfig = field(default_factory=EngineConfig)
    intelligence: IntelligenceConfig = field(default_factory=IntelligenceConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    tools: ToolsConfig = field(default_factory=ToolsConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    speech: SpeechConfig = field(default_factory=SpeechConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    grandpa_voice: GrandpaVoiceConfig = field(default_factory=GrandpaVoiceConfig)
    user: UserConfig = field(default_factory=UserConfig)


TABLES: tuple[str, ...] = (
    "engine",
    "intelligence",
    "agent",
    "tools",
    "server",
    "security",
    "scheduler",
    "voice",
    "speech",
    "tts",
    "grandpa_voice",
    "user",
)
"""The ``config.toml`` tables, in the order they are applied."""

TOP_LEVEL_KEYS: tuple[str, ...] = (
    "installed_at",
    "installer_version",
    "fullscreen",
    "last_used_mode",
)

__all__ = [
    "DEFAULT_TTS_BACKEND",
    "TABLES",
    "TOP_LEVEL_KEYS",
    "AgentConfig",
    "BrowserConfig",
    "EngineConfig",
    "GrandpaConfig",
    "GrandpaVoiceConfig",
    "IntelligenceConfig",
    "NativeEngineConfig",
    "OllamaEngineConfig",
    "SchedulerConfig",
    "SecurityConfig",
    "ServerAuthConfig",
    "ServerConfig",
    "SpeechConfig",
    "TTSConfig",
    "ToolsConfig",
    "UserConfig",
    "VoiceConfig",
]
