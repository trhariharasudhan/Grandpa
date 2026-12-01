"""AMD-specific hardware tests."""

from __future__ import annotations

import pytest

from grandpa.platform.core.config import (
    GpuInfo,
    HardwareInfo,
    recommend_engine,
)

pytestmark = pytest.mark.amd


# ---------------------------------------------------------------------------
# Detection / rocm-smi parsing
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# Engine recommendation
# ---------------------------------------------------------------------------


class TestAMDEngineRecommendation:
    """All supported Windows hardware uses the local Ollama runtime."""

    def test_mi300x_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="AMD EPYC 9654",
            cpu_count=96,
            ram_gb=768.0,
            gpu=GpuInfo(
                vendor="amd",
                name="AMD Instinct MI300X",
                vram_gb=192.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_mi350_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="AMD EPYC 9654",
            cpu_count=96,
            ram_gb=768.0,
            gpu=GpuInfo(
                vendor="amd",
                name="AMD Instinct MI350X",
                vram_gb=288.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_amd_consumer_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="AMD Ryzen 9 7950X",
            cpu_count=32,
            ram_gb=64.0,
            gpu=GpuInfo(
                vendor="amd",
                name="AMD Radeon RX 7900 XTX",
                vram_gb=24.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_amd_generic_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="AMD EPYC",
            cpu_count=64,
            ram_gb=256.0,
            gpu=GpuInfo(vendor="amd", name="AMD GPU", vram_gb=0.0, count=1),
        )
        assert recommend_engine(hw) == "ollama"

    def test_amd_multi_gpu_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="AMD EPYC 9654",
            cpu_count=128,
            ram_gb=1024.0,
            gpu=GpuInfo(
                vendor="amd",
                name="AMD Instinct MI300X",
                vram_gb=192.0,
                count=4,
            ),
        )
        assert recommend_engine(hw) == "ollama"
