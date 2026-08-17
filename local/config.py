"""
爱直播 - 桌面客户端配置

桌面客户端连接云端服务，配置通过环境变量覆盖（前缀 AIZHIBO_DESKTOP_）。
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class DesktopSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AIZHIBO_DESKTOP_",
        env_file=".env.desktop",
        extra="ignore",
    )

    # ---- 云端服务地址 ----
    cloud_ws_url: str = "ws://127.0.0.1:8000/ws/client"
    cloud_api_url: str = "http://127.0.0.1:8000"

    # ---- 本地服务 ----
    local_api_port: int = 18000
    local_api_host: str = "127.0.0.1"

    # ---- 录制配置 ----
    record_output_dir: str = "./data/records"
    record_format: str = "mp4"  # mp4 / flv / mkv
    record_quality: str = "high"  # low / medium / high

    # ---- 数据库 ----
    db_path: str = "./data/aizhibo.db"

    # ---- 日志 ----
    log_level: str = "INFO"
    log_dir: str = "./data/logs"

    @property
    def local_api_url(self) -> str:
        return f"http://{self.local_api_host}:{self.local_api_port}"

    @property
    def cloud_ws_url_with_token(self) -> str:
        """返回带 Token 的 WebSocket URL（需先调用 set_token）"""
        return self.cloud_ws_url


# 全局设置实例
desktop_settings = DesktopSettings()

# 运行时 Token（登录后设置）
_jwt_token: str = ""


def set_jwt_token(token: str) -> None:
    """设置 JWT Token（登录后调用）"""
    global _jwt_token
    _jwt_token = token


def get_ws_url_with_token() -> str:
    """获取带 Token 的 WebSocket URL"""
    if "?" in desktop_settings.cloud_ws_url:
        return f"{desktop_settings.cloud_ws_url}&token={_jwt_token}"
    return f"{desktop_settings.cloud_ws_url}?token={_jwt_token}"
