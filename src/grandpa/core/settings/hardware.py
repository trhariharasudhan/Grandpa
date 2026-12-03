"""What this machine has, and the model that fits it.

Grandpa runs on a Windows laptop (CPU, sometimes an NVIDIA GPU) and on a
Linux ARM home server, so detection uses ``nvidia-smi``, ``psutil`` and
``/proc``. Anything that cannot be read is left
at zero rather than guessed.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_GIB = 1024**3


@dataclass(slots=True)
class GpuInfo:
    vendor: str = ""
    name: str = ""
    vram_gb: float = 0.0
    compute_capability: str = ""
    count: int = 0


@dataclass(slots=True)
class HardwareInfo:
    platform: str = ""
    cpu_brand: str = ""
    cpu_count: int = 0
    ram_gb: float = 0.0
    gpu: Optional[GpuInfo] = None


def _output(command: list[str]) -> str:
    """stdout of ``command``, or ``""`` if it is missing, slow or fails."""
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell
            command, capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip()


_NVIDIA_QUERY = (
    "nvidia-smi",
    "--query-gpu=name,memory.total,count,compute_cap",
    "--format=csv,noheader,nounits",
)


def _nvidia_gpu() -> Optional[GpuInfo]:
    """The first NVIDIA card, from ``nvidia-smi``; None without one."""
    if not shutil.which("nvidia-smi"):
        return None
    first = next(iter(_output(list(_NVIDIA_QUERY)).splitlines()), "")
    name, mib, count, capability, *_ = [
        *(c.strip() for c in first.split(",")),
        "",
        "",
        "",
        "",
    ]
    try:
        return GpuInfo(
            "nvidia", name, round(float(mib) / 1024, 1), capability, int(count)
        )
    except ValueError:
        return None


def _cpu_brand() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        try:
            for line in cpuinfo.read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or "unknown"


def _total_ram_gb() -> float:
    """Installed memory in GiB (one decimal), 0.0 when it cannot be read."""
    try:
        import psutil

        return round(psutil.virtual_memory().total / _GIB, 1)
    except Exception:  # noqa: BLE001 - unknown is 0, never a guess
        return 0.0


def detect_hardware() -> HardwareInfo:
    return HardwareInfo(
        platform=platform.system().lower(),
        cpu_brand=_cpu_brand(),
        cpu_count=os.cpu_count() or 1,
        ram_gb=_total_ram_gb(),
        gpu=_nvidia_gpu(),
    )


def recommend_engine(hw: HardwareInfo) -> str:
    """Ollama is the engine Grandpa supports on every machine."""
    return "ollama"


def _available_memory_gb(hw: HardwareInfo) -> float:
    """Memory a model can use: 90% of all VRAM, else 80% of RAM above 4 GB
    left for Windows and the apps."""
    if hw.gpu and hw.gpu.vram_gb > 0:
        return hw.gpu.vram_gb * max(hw.gpu.count, 1) * 0.9
    if hw.ram_gb > 0:
        return (hw.ram_gb - 4) * 0.8
    return 0.0


BRAIN_MODEL = "odin-brain:latest"
MINI_MODEL = "odin-mini:latest"
BRAIN_MIN_GB = 6.0
"""odin-brain (8.2B, ~5.2 GB on disk) needs about 6 GB free; below that a
machine gets odin-mini, which loads in 0.4 GB."""


def recommend_model(hw: HardwareInfo, engine: str) -> str:
    """odin-brain when it fits, else odin-mini, else nothing.

    odin-brain is the default because it is the role model that calls
    actions reliably: 15/15 over five goals tried three times each, against
    odin-mini's 0/15. A smaller machine still gets a working chat model.
    """
    if engine != "ollama":
        return ""
    memory = _available_memory_gb(hw)
    if memory <= 0:
        return ""
    return BRAIN_MODEL if memory >= BRAIN_MIN_GB else MINI_MODEL


def estimated_download_gb(parameter_count_b: float) -> float:
    """Rough Q4_K_M download size: half a byte per weight, plus 10%."""
    return parameter_count_b * 0.5 * 1.1


__all__ = [
    "BRAIN_MODEL",
    "GpuInfo",
    "HardwareInfo",
    "MINI_MODEL",
    "detect_hardware",
    "estimated_download_gb",
    "recommend_engine",
    "recommend_model",
]
