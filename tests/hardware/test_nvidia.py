"""NVIDIA-specific hardware tests."""

from __future__ import annotations

import pytest

from grandpa.platform.core.config import (
    GpuInfo,
    HardwareInfo,
    recommend_engine,
)

pytestmark = pytest.mark.nvidia


# ---------------------------------------------------------------------------
# Detection / nvidia-smi parsing
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# Engine recommendation
# ---------------------------------------------------------------------------


class TestNVIDIAEngineRecommendation:
    """Tests that NVIDIA cards map to the correct inference engine."""

    def test_a100_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="EPYC",
            cpu_count=64,
            ram_gb=512.0,
            gpu=GpuInfo(
                vendor="nvidia",
                name="NVIDIA A100-SXM4-80GB",
                vram_gb=80.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_h100_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="EPYC",
            cpu_count=64,
            ram_gb=512.0,
            gpu=GpuInfo(
                vendor="nvidia",
                name="NVIDIA H100 80GB HBM3",
                vram_gb=80.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_v100_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="Xeon",
            cpu_count=32,
            ram_gb=256.0,
            gpu=GpuInfo(
                vendor="nvidia",
                name="NVIDIA Tesla V100-SXM2-32GB",
                vram_gb=32.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_rtx_4090_recommends_ollama(self):
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="i9-14900K",
            cpu_count=24,
            ram_gb=64.0,
            gpu=GpuInfo(
                vendor="nvidia",
                name="NVIDIA GeForce RTX 4090",
                vram_gb=24.0,
                count=1,
            ),
        )
        assert recommend_engine(hw) == "ollama"

    def test_multi_gpu_config(self):
        """Multi-GPU systems still use the supported Ollama runtime."""
        hw = HardwareInfo(
            platform="linux",
            cpu_brand="EPYC",
            cpu_count=128,
            ram_gb=1024.0,
            gpu=GpuInfo(vendor="nvidia", name="NVIDIA H100", vram_gb=80.0, count=8),
        )
        assert recommend_engine(hw) == "ollama"
        assert hw.gpu.count == 8
