"""What Grandpa reads about the machine, and the model it picks from that."""

from __future__ import annotations

import pytest

from grandpa.core.settings import hardware
from grandpa.core.settings.hardware import (
    BRAIN_MODEL,
    MINI_MODEL,
    GpuInfo,
    HardwareInfo,
    detect_hardware,
    estimated_download_gb,
    recommend_engine,
    recommend_model,
)


def _laptop(ram_gb: float, gpu: GpuInfo | None = None) -> HardwareInfo:
    return HardwareInfo("windows", "AMD Ryzen 5 7520U", 8, ram_gb, gpu)


def test_this_machine_is_read_without_guessing() -> None:
    found = detect_hardware()
    assert found.cpu_count >= 1
    assert found.ram_gb > 0  # psutil knows the memory on every platform
    assert found.platform


def test_unknown_memory_is_zero_not_a_guess(monkeypatch) -> None:
    import psutil

    def broken():
        raise OSError("no access")

    monkeypatch.setattr(psutil, "virtual_memory", broken)
    assert hardware._total_ram_gb() == 0.0


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (
            "NVIDIA GeForce RTX 4060, 8188, 1, 8.9",
            GpuInfo("nvidia", "NVIDIA GeForce RTX 4060", 8.0, "8.9", 1),
        ),
        ("Tesla T4, 15360, 2, 7.5", GpuInfo("nvidia", "Tesla T4", 15.0, "7.5", 2)),
        ("", None),
        ("half a line", None),
    ],
)
def test_nvidia_smi_lines_are_read(monkeypatch, line, expected) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
    monkeypatch.setattr(hardware, "_output", lambda command: line)
    assert hardware._nvidia_gpu() == expected


def test_no_nvidia_smi_means_no_gpu(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: None)
    assert hardware._nvidia_gpu() is None


def test_ollama_is_the_engine_on_every_machine() -> None:
    assert recommend_engine(_laptop(16)) == "ollama"
    assert recommend_engine(_laptop(4, GpuInfo("nvidia", "x", 24.0, "", 4))) == "ollama"


@pytest.mark.parametrize(
    ("machine", "model"),
    [
        (_laptop(16), BRAIN_MODEL),  # Captain's laptop: 16 GB, no GPU
        (_laptop(8), MINI_MODEL),  # (8 - 4) * 0.8 = 3.2 GB free: too small
        (_laptop(4), ""),  # nothing left once Windows has its share
        (_laptop(0), ""),  # memory unknown
        (_laptop(4, GpuInfo("nvidia", "RTX", 8.0, "", 1)), BRAIN_MODEL),  # VRAM counts
    ],
)
def test_the_model_that_fits(machine, model) -> None:
    assert recommend_model(machine, "ollama") == model


def test_other_engines_get_no_model_advice() -> None:
    assert recommend_model(_laptop(64), "native") == ""


def test_download_size_is_about_half_a_byte_per_weight() -> None:
    assert estimated_download_gb(8.0) == pytest.approx(4.4)
