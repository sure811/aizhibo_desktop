"""
爱直播 - 桌面客户端 WebSocket 连接

连接云端服务，接收直播事件和录制指令。

消息协议：与云端 cloud/ws/protocol.py 保持一致
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import threading
from typing import Any, Callable, Dict, Optional

import websockets

from local.config import desktop_settings, get_ws_url_with_token
from local.ws.protocol import MessageType, parse_message

logger = logging.getLogger("aizhibo-ws-client")

# 全局 WebSocket 连接
_ws_connection: Optional[websockets.WebSocketClientProtocol] = None
_ws_thread: Optional[threading.Thread] = None
_running: bool = False
_reconnect_delay: int = 5  # 重连延迟（秒）
_max_reconnect_delay: int = 60  # 最大重连延迟
_message_handlers: Dict[str, Callable] = {}  # 消息处理器


def register_handler(msg_type: str, handler: Callable[[Dict], None]) -> None:
    """
    注册消息处理器

    Usage:
        def on_live_start(payload):
            print(f"开播了！{payload}")

        register_handler(MessageType.LIVE_START, on_live_start)
    """
    _message_handlers[msg_type] = handler
    logger.debug(f"[WS] 注册消息处理器: {msg_type}")


async def _handle_message(message: Dict) -> None:
    """处理收到的消息"""
    msg_type = message.get("type", "")
    payload = message.get("payload", {})

    logger.debug(f"[WS] 收到消息: {msg_type}")

    # 调用注册的处理器
    handler = _message_handlers.get(msg_type)
    if handler:
handler(message)
        try:
            handler(payload)
        except Exception as e:
            logger.error(f"[WS] 消息处理失败: {msg_type}, error={e}")
    else:
        logger.warning(f"[WS] 未注册的消息类型: {msg_type}")


async def _send_message(msg_type: str, payload: Any = None) -> None:
    """发送消息到云端"""
    global _ws_connection
    if not _ws_connection:
        logger.warning("[WS] 未连接，无法发送消息")
        return

    msg = {
        "type": msg_type,
        "payload": payload or {},
        "timestamp": time.time(),
    }

    try:
        await _ws_connection.send(json.dumps(msg))
        logger.debug(f"[WS] 发送消息: {msg_type}")
    except Exception as e:
        logger.error(f"[WS] 发送消息失败: {e}")


def send_message(msg_type: str, payload: Any = None) -> None:
    """线程安全的消息发送（从主线程调用）"""
    asyncio.run_coroutine_threadsafe(
        _send_message(msg_type, payload),
        asyncio.get_event_loop(),
    )


async def _ws_connect() -> None:
    """WebSocket 连接主循环"""
    global _ws_connection, _reconnect_delay

    ws_url = get_ws_url_with_token()
    if not ws_url:
        logger.error("[WS] WebSocket URL 为空，请先登录获取 Token")
        return

    while _running:
        try:
            logger.info(f"[WS] 正在连接云端: {ws_url[:50]}...")
            
            async with websockets.connect(ws_url) as ws:
                _ws_connection = ws
                _reconnect_delay = 5  # 重置重连延迟
                logger.info("[WS] 已连接到云端")

                # 启动心跳任务
                heartbeat_task = asyncio.create_task(_heartbeat_loop(ws))

                # 接收消息循环
                async for message_str in ws:
                    try:
                        message = json.loads(message_str)
                        await _handle_message(message)
                    except json.JSONDecodeError:
                        logger.warning(f"[WS] 收到非 JSON 消息: {message_str[:100]}")
                    except Exception as e:
                        logger.error(f"[WS] 消息处理异常: {e}")

                # 连接关闭
                heartbeat_task.cancel()
                _ws_connection = None
                logger.warning("[WS] 连接已断开")

        except websockets.exceptions.InvalidURI as e:
            logger.error(f"[WS] WebSocket URL 无效: {e}")
            break
        except Exception as e:
            logger.error(f"[WS] 连接异常: {e}")

        if _running:
            logger.info(f"[WS] {_reconnect_delay} 秒后重连...")
            await asyncio.sleep(_reconnect_delay)
            # 指数退避
            _reconnect_delay = min(_reconnect_delay * 2, _max_reconnect_delay)


async def _heartbeat_loop(ws) -> None:
    """心跳循环"""
    while _running:
        try:
            await asyncio.sleep(30)  # 每 30 秒发送一次心跳
            ping_msg = {
                "type": MessageType.PING,
                "payload": {"time": time.time()},
                "timestamp": time.time(),
            }
            await ws.send(json.dumps(ping_msg))
            logger.debug("[WS] 心跳已发送")
        except Exception as e:
            logger.error(f"[WS] 心跳发送失败: {e}")
            break


def start_ws_client() -> None:
    """启动 WebSocket 客户端（在新线程中）"""
    global _ws_thread, _running

    if _ws_thread and _ws_thread.is_alive():
        logger.warning("[WS] WebSocket 客户端已在运行")
        return

    _running = True
    _ws_thread = threading.Thread(
        target=_run_ws_loop,
        daemon=True,
        name="WS-Client",
    )
    _ws_thread.start()
    logger.info("[WS] WebSocket 客户端已启动")


def stop_ws_client() -> None:
    """停止 WebSocket 客户端"""
    global _running, _ws_connection

    _running = False
    if _ws_connection:
        asyncio.run_coroutine_threadsafe(
            _ws_connection.close(),
            asyncio.get_event_loop(),
        )
    logger.info("[WS] WebSocket 客户端已停止")


def _run_ws_loop() -> None:
    """在新线程中运行 WebSocket 事件循环"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(_ws_connect())


def is_connected() -> bool:
    """检查是否已连接"""
    return _ws_connection is not None


# ---------------------------------------------------------------------------
# 默认消息处理器
# ---------------------------------------------------------------------------
def _default_live_start_handler(payload: Dict) -> None:
    """默认开播通知处理器"""
    logger.info(f"[WS] 开播通知: {payload.get('anchor_name', '')}")
    # TODO: 触发本地录制


def _default_live_stop_handler(payload: Dict) -> None:
    """默认下播通知处理器"""
    logger.info("[WS] 下播通知")
    # TODO: 停止本地录制


def _default_danmaku_handler(payload: Dict) -> None:
    """默认弹幕消息处理器"""
    logger.debug(f"[WS] 弹幕: {payload.get('user_name', '')}: {payload.get('content', '')}")


# 注册默认处理器
register_handler(MessageType.LIVE_START, _default_live_start_handler)
register_handler(MessageType.LIVE_STOP, _default_live_stop_handler)
register_handler(MessageType.DANMAKU, _default_danmaku_handler)
