"""
爱直播 - 桌面客户端 WebSocket 消息协议

与云端 cloud/ws/protocol.py 保持一致。
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional
import time


# ---------------------------------------------------------------------------
# 消息类型枚举
# ---------------------------------------------------------------------------
class MessageType(str, Enum):
    """WebSocket 消息类型"""

    # ---- 连接管理 ----
    HELLO = "hello"                        # 服务端 → 客户端：连接成功
    WELCOME = "welcome"                   # 客户端 → 服务端：认证成功
    PING = "ping"                         # 心跳请求
    PONG = "pong"                         # 心跳响应

    # ---- 直播事件（服务端 → 客户端）----
    LIVE_START = "live_start"              # 开播通知（含流地址）
    LIVE_STOP = "live_stop"                # 下播通知
    LIVE_PAUSE = "live_pause"             # 直播暂停
    LIVE_RESUME = "live_resume"           # 直播恢复

    # ---- 弹幕与互动（服务端 → 客户端）----
    DANMAKU = "danmaku"                   # 弹幕消息
    GIFT = "gift"                         # 礼物消息
    LIKE = "like"                         # 点赞消息
    SHARE = "share"                       # 分享消息
    FOLLOW = "follow"                     # 关注消息

    # ---- 商品与销量（服务端 → 客户端）----
    SALES_UPDATE = "sales_update"          # 销量更新
    PRODUCT_PUSH = "product_push"          # 商品推送（上架/下架）

    # ---- 控制指令（双向）----
    COMMAND = "command"                    # 控制指令
    COMMAND_RESULT = "command_result"      # 指令执行结果

    # ---- 客户端上报（客户端 → 服务端）----
    CLIENT_STATUS = "client_status"        # 客户端状态上报
    RECORD_STATUS = "record_status"        # 录制状态上报

    # ---- 错误 ----
    ERROR = "error"                        # 错误消息


# ---------------------------------------------------------------------------
# 消息解析
# ---------------------------------------------------------------------------
def parse_message(message_str: str) -> Dict[str, Any]:
    """
    解析收到的 WebSocket 消息

    Args:
        message_str: JSON 字符串

    Returns:
        消息字典，包含 type 和 payload
    """
    import json
    return json.loads(message_str)


def build_message(
    msg_type: str,
    payload: Any = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    构建标准 WebSocket 消息

    Args:
        msg_type: 消息类型（使用 MessageType 枚举）
        payload: 消息内容
        request_id: 可选，请求 ID

    Returns:
        标准消息字典
    """
    msg = {
        "type": msg_type,
        "payload": payload or {},
        "timestamp": time.time(),
    }
    if request_id:
        msg["request_id"] = request_id
    return msg


def build_client_status(status: str, extra: Optional[Dict] = None) -> Dict:
    """构建客户端状态上报消息"""
    payload = {"status": status}
    if extra:
        payload.update(extra)
    return build_message(MessageType.CLIENT_STATUS, payload)


def build_record_status(
    is_recording: bool,
    live_id: str = "",
    extra: Optional[Dict] = None,
) -> Dict:
    """构建录制状态上报消息"""
    payload = {
        "is_recording": is_recording,
        "live_id": live_id,
    }
    if extra:
        payload.update(extra)
    return build_message(MessageType.RECORD_STATUS, payload)
