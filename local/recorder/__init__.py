"""
录制引擎模块
"""
from __future__ import annotations

from local.recorder.ffmpeg import (
    RecorderEngine,
    RecordStatus,
    get_recorder,
    start_recording,
    stop_recording,
)

__all__ = [
    "RecorderEngine",
    "RecordStatus",
    "get_recorder",
    "start_recording",
    "stop_recording",
]
