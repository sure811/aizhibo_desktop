"""
爱直播 - 本地直播录制引擎（FFmpeg）

使用 FFmpeg 录制直播流，支持：
  - 多种格式（MP4/FLV/MKV）
  - 自动重连
  - 分段录制
  - 录制状态回调
"""
from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from local.config import desktop_settings

logger = logging.getLogger("aizhibo-recorder")


# ---------------------------------------------------------------------------
# 录制状态枚举
# ---------------------------------------------------------------------------
class RecordStatus:
    """录制状态"""
    IDLE = "idle"              # 空闲
    RECORDING = "recording"    # 录制中
    PAUSED = "paused"          # 暂停
    STOPPING = "stopping"      # 停止中
    ERROR = "error"             # 错误


# ---------------------------------------------------------------------------
# 录制引擎
# ---------------------------------------------------------------------------
class RecorderEngine:
    """
    基于 FFmpeg 的录制引擎

    使用示例：
        engine = RecorderEngine()
        engine.start("https://example.com/live.m3u8", "my_live.mp4")
        time.sleep(60)
        engine.stop()
    """

    def __init__(self):
        self._process: Optional[subprocess.Popen] = None
        self._status: str = RecordStatus.IDLE
        self._status_callback: Optional[Callable[[str, dict], None]] = None
        self._record_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._output_file: str = ""
        self._stream_url: str = ""
        self._start_time: float = 0
        self._file_size: int = 0

    def set_status_callback(self, callback: Callable[[str, dict], None]) -> None:
        """
        设置状态回调

        callback 参数：
          - status: 当前状态（RecordStatus）
          - info: 附加信息（文件名、文件大小、录制时长等）
        """
        self._status_callback = callback

    def _notify_status(self, status: str, extra: Optional[dict] = None) -> None:
        """通知状态变化"""
        self._status = status
        if self._status_callback:
            info = extra or {}
            info.update({
                "output_file": self._output_file,
                "stream_url": self._stream_url,
                "duration": time.time() - self._start_time if self._start_time > 0 else 0,
                "file_size": self._get_file_size(),
            })
            try:
                self._status_callback(status, info)
            except Exception as e:
                logger.error(f"[Recorder] 状态回调失败: {e}")

    def _get_file_size(self) -> int:
        """获取当前录制文件大小"""
        try:
            if os.path.exists(self._output_file):
                return os.path.getsize(self._output_file)
        except Exception:
            pass
        return 0

    def _build_ffmpeg_cmd(self, stream_url: str, output_file: str) -> list:
        """
        构建 FFmpeg 命令行

        参数说明：
          - -i: 输入流地址
          - -c copy: 直接复制流，不重新编码（速度快）
          - -f: 输出格式
          - -timeout: 超时时间（微秒）
          - -reconnect: 自动重连
          - -reconnect_streamed: 流式重连
          - -reconnect_delay_max: 最大重连延迟
        """
        cmd = [
            "ffmpeg",
            "-y",                       # 覆盖输出文件
            "-reconnect", "1",          # 启用重连
            "-reconnect_streamed", "1", # 流式重连
            "-reconnect_delay_max", "10",  # 最大重连延迟 10 秒
            "-i", stream_url,            # 输入流
            "-c", "copy",               # 直接复制，不重新编码
        ]

        # 根据输出格式添加参数
        ext = os.path.splitext(output_file)[1].lower()
        if ext == ".mp4":
            cmd.extend(["-f", "mp4"])
            # MP4 需要特殊处}
        elif ext == ".flv":
            cmd.extend(["-f", "flv"])
        elif ext == ".mkv":
            cmd.extend(["-f", "matrosk"])
        # 输出文件
        cmd.append(output_file)

        return cmd

    def _record_loop(self, stream_url: str, output_file: str) -> None:
        """
        录制主循环

        支持自动重连
        """
        retry_count = 0
        max_retries = 3

        while not self._stop_event.is_set():
            try:
                self._notify_status(RecordStatus.RECORDING, {
                    "message": "开始录制" if retry_count == 0 else f"重连中（{retry_count}）",
                })

                cmd = self._build_ffmpeg_cmd(stream_url, output_file)
                logger.info(f"[Recorder] 执行命令: {' '.join(cmd[:8])}...")

                self._process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    universal_newlines=True,
                )

                self._start_time = time.time()
                retry_count = 0  # 成功启动后重置重试计数

                # 等待进程结束
                while self._process and self._process.poll() is None:
                    if self._stop_event.is_set():
                        self._process.terminate()
                        break
                    time.sleep(0.5)

                # 检查是否正常结束
                if self._process and self._process.returncode == 0:
                    logger.info("[Recorder] FFmpeg 正常结束")
                    break
                elif self._stop_event.is_set():
                    logger.info("[Recorder] 用户停止录制")
                    break
                else:
                    # 异常结束，尝试重连
                    retry_count += 1
                    if retry_count > max_retries:
                        self._notify_status(RecordStatus.ERROR, {
                            "message": f"录制失败，已重试 {max_retries} 次",
                        })
                        break
                    logger.warning(f"[Recorder] FFmpeg 异常结束，{3 ** retry_count} 秒后重连...")
                    time.sleep(3 ** retry_count)  # 指数退避

            except Exception as e:
                logger.error(f"[Recorder] 录制异常: {e}")
                if not self._stop_event.is_set():
                    retry_count += 1
                    if retry_count > max_retries:
                        self._notify_status(RecordStatus.ERROR, {
                            "message": f"录制异常: {e}",
                        })
                        break
                    time.sleep(3 ** retry_count)
                else:
                    break

        # 录制结束
        if not self._stop_event.is_set():
            self._notify_status(RecordStatus.IDLE, {
                "message": "录制完成",
                "final_file_size": self._get_file_size(),
            })

    def start(self, stream_url: str, output_file: str = "") -> bool:
        """
        开始录制

        Args:
            stream_url: 直播流地址（m3u8/flv/rtmp）
            output_file: 输出文件路径（可选，自动生成）

        Returns:
            是否成功启动
        """
        if self._status == RecordStatus.RECORDING:
            logger.warning("[Recorder] 已在录制中")
            return False

        # 生成输出文件名
        if not output_file:
            output_dir = Path(desktop_settings.record_output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_file = str(output_dir / f"live_{timestamp}.{desktop_settings.record_format}")

        self._stream_url = stream_url
        self._output_file = output_file
        self._stop_event.clear()

        # 启动录制线程
        self._record_thread = threading.Thread(
            target=self._record_loop,
            args=(stream_url, output_file),
            daemon=True,
            name="Recorder",
        )
        self._record_thread.start()

        logger.info(f"[Recorder] 开始录制: {stream_url} -> {output_file}")
        return True

    def stop(self) -> None:
        """停止录制"""
        if self._status != RecordStatus.RECORDING:
            logger.warning("[Recorder] 未录制")
            return

        logger.info("[Recorder] 停止录制...")
        self._notify_status(RecordStatus.STOPPING, {"message": "正在停止..."})
        self._stop_event.set()

        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=10)
            except Exception as e:
                logger.warning(f"[Recorder] 终止 FFmpeg 失败: {e}")
                try:
                    self._process.kill()
                except Exception:
                    pass

        if self._record_thread:
            self._record_thread.join(timeout=10)

        self._status = RecordStatus.IDLE
        logger.info("[Recorder] 录制已停止")

    def pause(self) -> None:
        """暂停录制（TODO）"""
        logger.warning("[Recorder] 暂停功能暂未实现")

    def resume(self) -> None:
        """恢复录制（TODO）"""
        logger.warning("[Recorder] 恢复功能暂未实现")

    @property
    def status(self) -> str:
        """当前状态"""
        return self._status

    @property
    def is_recording(self) -> bool:
        """是否正在录制"""
        return self._status == RecordStatus.RECORDING

    def get_info(self) -> dict:
        """获取当前录制信息"""
        return {
            "status": self._status,
            "stream_url": self._stream_url,
            "output_file": self._output_file,
            "duration": time.time() - self._start_time if self._start_time > 0 else 0,
            "file_size": self._get_file_size(),
        }


# ---------------------------------------------------------------------------
# 全局录制引擎实例
# ---------------------------------------------------------------------------
_recorder_instance: Optional[RecorderEngine] = None


def get_recorder() -> RecorderEngine:
    """获取全局录制引擎实例"""
    global _recorder_instance
    if _recorder_instance is None:
        _recorder_instance = RecorderEngine()
    return _recorder_instance


def start_recording(stream_url: str, output_file: str = "") -> bool:
    """开始录制（快捷函数）"""
    return get_recorder().start(stream_url, output_file)


def stop_recording() -> None:
    """停止录制（快捷函数）"""
    get_recorder().stop()
