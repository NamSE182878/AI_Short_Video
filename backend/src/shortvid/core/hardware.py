"""Hardware detection and tier recommendation (ADR-0003)."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

TIER_PRO_VRAM_GB = 16.0
TIER_STANDARD_VRAM_GB = 7.5


@dataclass(frozen=True)
class GpuInfo:
    name: str
    vram_gb: float
    vendor: str = "unknown"


@dataclass(frozen=True)
class HardwareInfo:
    cpu_count: int
    ram_gb: float
    gpus: list[GpuInfo] = field(default_factory=list)

    @property
    def best_vram_gb(self) -> float:
        return max((g.vram_gb for g in self.gpus), default=0.0)


def recommend_tier(info: HardwareInfo) -> str:
    vram = info.best_vram_gb
    if vram >= TIER_PRO_VRAM_GB:
        return "pro"
    if vram >= TIER_STANDARD_VRAM_GB:
        return "standard"
    return "lite"


def _ram_gb() -> float:
    if sys.platform == "win32":

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(MemoryStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.ullTotalPhys / 1024**3
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except (ValueError, OSError, AttributeError):
        return 0.0


def _nvidia_gpus() -> list[GpuInfo]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return []
    gpus = []
    for line in out.strip().splitlines():
        name, _, mem = line.rpartition(",")
        try:
            gpus.append(GpuInfo(name.strip(), float(mem) / 1024, "nvidia"))
        except ValueError:
            continue
    return gpus


def detect() -> HardwareInfo:
    # Only NVIDIA (CUDA) GPUs count for now; AMD/Apple support is a later roadmap item.
    return HardwareInfo(cpu_count=os.cpu_count() or 1, ram_gb=_ram_gb(), gpus=_nvidia_gpus())
