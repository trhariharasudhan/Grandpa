"""Settings: defaults, reading config.toml, repairs and the templates."""

from __future__ import annotations

from pathlib import Path

import pytest

import grandpa.core.settings.files as files
from grandpa.core.config import (
    REMOVED_CONFIG_KEYS,
    GrandpaConfig,
    HardwareInfo,
    SecurityConfig,
    ServerConfig,
    apply_security_profile,
    consume_config_recovery_warnings,
    generate_default_toml,
    generate_minimal_toml,
    load_config,
    recommend_engine,
    recommend_model,
    validate_config_key,
    validate_ollama_num_ctx,
)


@pytest.fixture(autouse=True)
def _fresh() -> None:
    load_config.cache_clear()
    consume_config_recovery_warnings()
    yield
    load_config.cache_clear()


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_are_local() -> None:
    cfg = GrandpaConfig()
    assert cfg.engine.default == "ollama"
    assert cfg.engine.ollama.num_ctx == 8192
    assert cfg.server.host == "127.0.0.1"
    assert cfg.server.device_llm is False
    assert cfg.tools.chat_tool_loop is True


def test_generation_defaults() -> None:
    cfg = GrandpaConfig()
    assert cfg.intelligence.temperature == 0.7
    assert cfg.intelligence.max_tokens == 1024


def test_reads_values_from_the_file(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
[engine.ollama]
num_ctx = 1024
host = "http://10.0.0.5:11434"

[intelligence]
default_model = "odin-mini:latest"

[server]
port = 9000
cors_origins = ["http://localhost:3000"]

[voice]
vocabulary = ["Hari", "Salem"]

[user]
username = "Captain"
""",
    )
    cfg = load_config(path)
    assert cfg.engine.ollama.num_ctx == 1024
    assert cfg.engine.ollama_host == "http://10.0.0.5:11434"
    assert cfg.intelligence.default_model == "odin-mini:latest"
    assert cfg.server.port == 9000
    assert cfg.server.cors_origins == ["http://localhost:3000"]
    assert cfg.voice.vocabulary == "Hari,Salem"
    assert cfg.user.username == "Captain"


def test_old_key_names_still_work(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
[agent]
temperature = 0.2

[memory]
context_injection = false

[profile]
display_name = "Captain"
""",
    )
    cfg = load_config(path)
    assert cfg.intelligence.temperature == 0.2
    assert cfg.agent.context_from_memory is False
    assert cfg.user.username == "Captain"


def test_retired_tables_are_ignored(tmp_path: Path) -> None:
    path = _write(tmp_path, "[learning]\nenabled = true\n[telemetry]\nenabled = true\n")
    cfg = load_config(path)
    assert not hasattr(cfg, "learning")
    assert consume_config_recovery_warnings() == []


def test_bad_context_length_in_the_file_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, "[engine.ollama]\nnum_ctx = 10\n")
    with pytest.raises(ValueError):
        load_config(path)


@pytest.mark.parametrize("value", [True, 1.5, "8192", 255, 262_145])
def test_rejects_bad_context_lengths(value: object) -> None:
    with pytest.raises(ValueError):
        validate_ollama_num_ctx(value)


def test_a_broken_file_is_backed_up_and_replaced(tmp_path: Path) -> None:
    path = _write(tmp_path, "[broken")
    cfg = load_config(path)
    assert cfg.engine.default == "ollama"
    assert list(tmp_path.glob("config.toml.corrupt-*"))
    assert "[engine]" in path.read_text(encoding="utf-8")
    assert consume_config_recovery_warnings() == [files.CONFIG_RECOVERY_MESSAGE]


def test_removed_security_keys_are_not_settings() -> None:
    for dotted in REMOVED_CONFIG_KEYS:
        with pytest.raises(ValueError):
            validate_config_key(dotted)


def test_a_removed_key_in_the_file_warns(tmp_path: Path) -> None:
    path = _write(tmp_path, "[security]\nrate_limit_rpm = 120\n")
    load_config(path)
    notices = consume_config_recovery_warnings()
    assert any("security.rate_limit_rpm" in n for n in notices), notices


def test_the_server_profile_opens_the_api_to_the_network() -> None:
    server = ServerConfig()
    apply_security_profile(SecurityConfig(profile="server"), server)
    assert server.host == "0.0.0.0"


def test_an_explicit_host_beats_the_profile(tmp_path: Path) -> None:
    path = _write(
        tmp_path, '[security]\nprofile = "server"\n[server]\nhost = "127.0.0.1"\n'
    )
    assert load_config(path).server.host == "127.0.0.1"


def test_an_unknown_profile_is_an_error() -> None:
    with pytest.raises(ValueError):
        apply_security_profile(SecurityConfig(profile="open"), ServerConfig())


def test_validate_config_key_types() -> None:
    assert validate_config_key("engine.ollama.host") is str
    assert validate_config_key("intelligence.temperature") is float
    assert validate_config_key("server.device_llm") is bool
    with pytest.raises(ValueError):
        validate_config_key("hardware.ram_gb")
    with pytest.raises(ValueError):
        validate_config_key("engine.ollama")
    with pytest.raises(ValueError):
        validate_config_key("engine")


def test_ollama_is_the_engine() -> None:
    assert recommend_engine(HardwareInfo()) == "ollama"


@pytest.mark.parametrize(
    ("ram", "model"),
    [(16.0, "odin-brain:latest"), (8.0, "odin-mini:latest"), (0.0, "")],
)
def test_the_recommended_model_fits_the_memory(ram: float, model: str) -> None:
    assert recommend_model(HardwareInfo(ram_gb=ram), "ollama") == model


def test_templates_parse_and_load(tmp_path: Path) -> None:
    hw = HardwareInfo(cpu_brand="Ryzen", cpu_count=8, ram_gb=16)
    for text in (
        generate_default_toml(hw),
        generate_minimal_toml(hw, host="http://127.0.0.1:11434"),
    ):
        path = _write(tmp_path, text)
        load_config.cache_clear()
        cfg = load_config(path)
        assert cfg.engine.default == "ollama"
        assert consume_config_recovery_warnings() == []


def test_minimal_template_uses_the_given_host() -> None:
    text = generate_minimal_toml(
        HardwareInfo(ram_gb=16), engine="ollama", host="http://127.0.0.1:11434"
    )
    assert 'host = "http://127.0.0.1:11434"' in text


def test_repository_ships_no_dotenv_example() -> None:
    assert not (Path(__file__).resolve().parents[2] / ".env.example").exists()
