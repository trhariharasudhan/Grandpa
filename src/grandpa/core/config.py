"""Grandpa's settings in one import.

``load_config()`` returns a :class:`GrandpaConfig` for this machine with the
values from ``~/.grandpa/config.toml`` on top. The code is split by job under
:mod:`grandpa.core.settings` (hardware, the setting tables, the file);
everything is re-exported here so callers have one place to import from.
"""

from __future__ import annotations

from grandpa.core.settings.files import (
    CONFIG_RECOVERY_FAILED_MESSAGE,
    CONFIG_RECOVERY_MESSAGE,
    DEFAULT_CONFIG_DIR,
    DEFAULT_CONFIG_PATH,
    REMOVED_CONFIG_KEYS,
    apply_security_profile,
    consume_config_recovery_warnings,
    generate_default_toml,
    generate_minimal_toml,
    load_config,
    validate_config_key,
    validate_grandpa_voice_setting,
    validate_ollama_num_ctx,
)
from grandpa.core.settings.hardware import (
    GpuInfo,
    HardwareInfo,
    _available_memory_gb,
    _total_ram_gb,
    detect_hardware,
    estimated_download_gb,
    recommend_engine,
    recommend_model,
)
from grandpa.core.settings.sections import (
    DEFAULT_TTS_BACKEND,
    AgentConfig,
    BrowserConfig,
    EngineConfig,
    GrandpaConfig,
    GrandpaVoiceConfig,
    IntelligenceConfig,
    NativeEngineConfig,
    OllamaEngineConfig,
    SchedulerConfig,
    SecurityConfig,
    ServerAuthConfig,
    ServerConfig,
    SpeechConfig,
    ToolsConfig,
    TTSConfig,
    UserConfig,
    VoiceConfig,
)

__all__ = [
    "CONFIG_RECOVERY_FAILED_MESSAGE",
    "CONFIG_RECOVERY_MESSAGE",
    "DEFAULT_CONFIG_DIR",
    "DEFAULT_CONFIG_PATH",
    "DEFAULT_TTS_BACKEND",
    "REMOVED_CONFIG_KEYS",
    "AgentConfig",
    "BrowserConfig",
    "EngineConfig",
    "GpuInfo",
    "GrandpaConfig",
    "GrandpaVoiceConfig",
    "HardwareInfo",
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
    "_available_memory_gb",
    "_total_ram_gb",
    "apply_security_profile",
    "consume_config_recovery_warnings",
    "detect_hardware",
    "estimated_download_gb",
    "generate_default_toml",
    "generate_minimal_toml",
    "load_config",
    "recommend_engine",
    "recommend_model",
    "validate_config_key",
    "validate_grandpa_voice_setting",
    "validate_ollama_num_ctx",
]
