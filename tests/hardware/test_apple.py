"""Apple Silicon hardware tests."""

from __future__ import annotations

import pytest

from grandpa.platform.core.config import (
    GpuInfo,
    HardwareInfo,
    recommend_engine,
)

pytestmark = pytest.mark.apple


# ---------------------------------------------------------------------------
# Detection / system_profiler parsing
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# Engine recommendation
# ---------------------------------------------------------------------------


class TestAppleEngineRecommendation:
    """The supported local runtime remains Ollama on detected hardware."""

    def test_m4_max_recommends_ollama(self):
        hw = HardwareInfo(
            platform="darwin",
            cpu_brand="Apple M4 Max",
            cpu_count=16,
            ram_gb=128.0,
            gpu=GpuInfo(vendor="apple", name="Apple M4 Max", vram_gb=128.0, count=1),
        )
        assert recommend_engine(hw) == "ollama"

    def test_unified_memory(self):
        """On Apple Silicon, GPU VRAM equals system RAM (unified memory)."""
        ram_gb = 192.0
        gpu = GpuInfo(vendor="apple", name="Apple M4 Ultra", vram_gb=ram_gb, count=1)
        hw = HardwareInfo(
            platform="darwin",
            cpu_brand="Apple M4 Ultra",
            cpu_count=24,
            ram_gb=ram_gb,
            gpu=gpu,
        )
        assert hw.gpu.vram_gb == hw.ram_gb
        assert recommend_engine(hw) == "ollama"
