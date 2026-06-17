"""
爱直播 Windows 桌面程序 - 主入口

架构：
  - FastAPI 后端在子线程中运行（端口 18000）
  - pywebview 创建原生桌面窗口，加载前端页面
  - 前端构建产物放在 web/ 目录下，由 FastAPI 静态服务提供

运行方式：
  - 开发模式：python main.py --dev（加载 http://localhost:5173）
  - 生产模式：python main.py（加载本地 web/index.html）
  - 打包后：双击 爱直播.exe
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# 日志文件（打包后无控制台，所有输出写入日志文件）
# ---------------------------------------------------------------------------
def _setup_logging():
    """将 stdout/stderr 重定向到日志文件（打包后无控制台窗口）"""
    import datetime
    if getattr(sys, "frozen", False):
        # 打包后：日志写到 exe 同级目录的 logs/ 下
        exe_dir = os.path.dirname(sys.executable)
        log_dir = os.path.join(exe_dir, "logs")
    else:
        # 开发环境：写到项目根目录的 logs/ 下
        log_dir = os.path.join(os.path.abspath(os.path.dirname(__file__)), "logs")

    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(
        log_dir,
        f"aizhibo_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )

    # 保存原始 stdout/stderr
    _original_stdout = sys.stdout
    _original_stderr = sys.stderr

    # 重定向到日志文件（同时保留控制台输出）
    log_f = open(log_file, "w", encoding="utf-8", buffering=1)
    sys.stdout = log_f
    sys.stderr = log_f

    # 同时输出到原始控制台（开发环境）
    if not getattr(sys, "frozen", False):
        sys.stdout = _Tee(_original_stdout, log_f)
        sys.stderr = _Tee(_original_stderr, log_f)

    print(f"[Log] 日志文件：{log_file}")
    return log_file


class _Tee:
    """将输出同时写到两个流（控制台 + 文件）"""
    def __init__(self, *streams):
        self._streams = streams

    def write(self, data):
        for s in self._streams:
            try:
                s.write(data)
            except Exception:
                pass

    def flush(self):
        for s in self._streams:
            try:
                s.flush()
            except Exception:
                pass


# 启动日志（必须在最前面，以便捕获后续所有输出）
_log_file = _setup_logging()

# ---------------------------------------------------------------------------
# 路径兼容：兼容开发环境和 PyInstaller 打包后的环境
# ---------------------------------------------------------------------------
def get_resource_path(relative_path: str) -> str:
    """获取资源的绝对路径，兼容开发环境和 PyInstaller 打包后的环境。

    - 开发环境：返回相对于项目根目录的路径
    - PyInstaller 打包后：返回 _MEIPASS 临时目录中的路径
    """
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller 打包后，资源被解压到临时目录
        return os.path.join(sys._MEIPASS, relative_path)
    # 开发环境：相对于当前文件所在目录
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relative_path)


# ---------------------------------------------------------------------------
# 路径配置
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.resolve()
# WEB_DIR：前端静态文件目录（开发时在 web/，打包后在 _MEIPASS/web/）
WEB_DIR = Path(get_resource_path("web"))
CONFIG_FILE = Path(get_resource_path("config.json"))

# DATA_DIR：运行时数据目录
# 开发模式：使用项目根目录下的 data/
# 打包模式：使用用户目录（见 config.py 的 _default_base_dir）
if getattr(sys, "frozen", False):
    # 打包后由 config.py 的 _default_base_dir() 处理
    DATA_DIR = Path(get_resource_path("data"))
else:
    DATA_DIR = BASE_DIR / "data"
    DATA_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 导入 FastAPI 应用（延迟导入，确保路径正确）
# ---------------------------------------------------------------------------
# aizhibo_service 是独立项目（非包结构，main.py 在项目根目录）
# 需将 aizhibo_service/ 目录本身加入 sys.path
# 路径：aizhibo_desktop/../aizhibo_service/
SERVICE_DIR = BASE_DIR.parent / "aizhibo_service"
# 打包后 aizhibo_service 的模块会被 PyInstaller 打包进 exe，
# 此时 SERVICE_DIR 可能不存在，但只要 pathex 和 hiddenimports 配置正确，
# import main (即 aizhibo_service/main.py) 就能正常工作
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

print(f"[Main] BASE_DIR = {BASE_DIR}")
print(f"[Main] SERVICE_DIR = {SERVICE_DIR} (exists: {SERVICE_DIR.exists()})")
print(f"[Main] WEB_DIR = {WEB_DIR} (exists: {WEB_DIR.exists()})")
print(f"[Main] sys.path[0] = {sys.path[0] if sys.path else 'EMPTY'}")

# ---------------------------------------------------------------------------
# 全局状态
# ---------------------------------------------------------------------------
fastapi_thread: Optional[threading.Thread] = None
fastapi_app = None
tray_icon = None
main_window = None


def start_fastapi(host: str = "127.0.0.1", port: int = 18000):
    """在子线程中启动 FastAPI 服务"""
    import uvicorn
    from fastapi.staticfiles import StaticFiles
    # aizhibo_service/ 目录已在 sys.path 中，直接 import main
    import main as service_main
    global fastapi_app
    fastapi_app = service_main.app

    # 挂载前端静态文件（兼容开发/打包环境）
    web_dir_str = str(WEB_DIR)
    if os.path.exists(web_dir_str):
        try:
            # 检查是否已经有根路径挂载，避免重复挂载
            if not any(getattr(r, "path", None) == "/" for r in fastapi_app.routes):
                fastapi_app.mount("/", StaticFiles(directory=web_dir_str, html=True), name="web")
                print(f"[FastAPI] 静态文件已挂载：{web_dir_str}")
        except Exception as e:
            print(f"[FastAPI] 静态文件挂载失败（可能已挂载）：{e}")
    else:
        print(f"[FastAPI] 警告：web/ 目录不存在：{web_dir_str}")

    print(f"[FastAPI] 启动中... {host}:{port}")
    uvicorn.run(
        fastapi_app,
        host=host,
        port=port,
        log_level="info",
        access_log=True,
    )


def wait_for_fastapi(url: str, timeout: int = 30) -> bool:
    """等待 FastAPI 服务就绪"""
    import httpx
    start = time.time()
    while time.time() - start < timeout:
        try:
            resp = httpx.get(f"{url}/api/health", timeout=2)
            if resp.status_code == 200:
                print(f"[FastAPI] 服务已就绪：{url}")
                return True
        except Exception:
            time.sleep(0.5)
    return False


def check_ffmpeg() -> bool:
    """检测 ffmpeg 是否可用"""
    import shutil
    # 检查程序目录下的 ffmpeg.exe / ffmpeg
    local_ffmpeg = BASE_DIR / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if local_ffmpeg.exists():
        return True
    # 检查 PATH 中是否有 ffmpeg
    if shutil.which("ffmpeg"):
        return True
    return False


def create_window(dev_mode: bool = False, port: int = 18000):
    """创建 pywebview 桌面窗口"""
    import webview

    global main_window

    # 确定前端 URL
    if dev_mode:
        frontend_url = "http://localhost:5173"
        print(f"[pywebview] 开发模式，加载：{frontend_url}")
    else:
        # 生产模式：加载本地 FastAPI 服务（静态文件由 FastAPI 挂载）
        frontend_url = f"http://127.0.0.1:{port}"
        print(f"[pywebview] 生产模式，加载：{frontend_url}")

    # 窗口关闭前回调
    def on_closing():
        """窗口关闭时，询问用户是最小化到托盘还是退出"""
        result = webview.windows[0].create_confirmation_dialog(
            "确认退出",
            "是否退出爱直播？\n\n选择「确定」退出程序\n选择「取消」最小化到系统托盘"
        )
        if result:
            cleanup_and_exit()
            return True  # 允许关闭
        else:
            # 最小化到托盘
            webview.windows[0].hide()
            show_tray_icon()
            return False  # 阻止关闭

    # 创建窗口
    main_window = webview.create_window(
        title="爱直播 - 直播录制 & AI 复盘分析",
        url=frontend_url,
        width=1400,
        height=900,
        min_size=(1000, 700),
        resizable=True,
        text_select=True,
        confirm_close=False,  # 我们自己处理关闭事件
    )

    # 设置关闭回调
    main_window.events.closing += on_closing

    return main_window


def show_tray_icon():
    """显示系统托盘图标"""
    global tray_icon
    if tray_icon is not None:
        return

    import pystray
    from PIL import Image, ImageDraw

    # 创建简单的托盘图标
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill=(102, 126, 234, 255))
    draw.text((20, 18), "Ai", fill=(255, 255, 255, 255))

    def on_show(icon, item):
        if webview.windows:
            webview.windows[0].show()
            webview.windows[0].restore()

    def on_exit(icon, item):
        cleanup_and_exit()
        icon.stop()

    tray_icon = pystray.Icon(
        "aizhibo",
        img,
        "爱直播",
        menu=pystray.Menu(
            pystray.MenuItem("显示窗口", on_show),
            pystray.MenuItem("退出", on_exit),
        )
    )
    # 在单独的线程中运行托盘图标
    threading.Thread(target=tray_icon.run, daemon=True).start()


def hide_tray_icon():
    """隐藏系统托盘图标"""
    global tray_icon
    if tray_icon is not None:
        tray_icon.stop()
        tray_icon = None


def cleanup_and_exit():
    """清理资源并退出"""
    print("[Main] 正在清理资源...")

    # 隐藏托盘图标
    hide_tray_icon()

    # 停止 FastAPI 子线程（通过 terminate 主进程方式）
    # 在 PyInstaller 打包后，可以直接退出
    print("[Main] 程序退出")
    os._exit(0)


def main():
    parser = argparse.ArgumentParser(description="爱直播 Windows 桌面程序")
    parser.add_argument("--dev", action="store_true", help="开发模式（加载 Vite 开发服务器）")
    parser.add_argument("--port", type=int, default=18000, help="FastAPI 后端端口（默认 18000）")
    args = parser.parse_args()

    dev_mode = args.dev
    port = args.port

    # 检测 ffmpeg
    if not check_ffmpeg():
        print("[警告] 未检测到 ffmpeg！录制功能将不可用。")
        print("        请将 ffmpeg.exe 放在程序目录下，或确保 ffmpeg 在 PATH 中。")

    # 启动 FastAPI（非开发模式下需要）
    if not dev_mode:
        global fastapi_thread
        fastapi_thread = threading.Thread(
            target=start_fastapi,
            kwargs={"port": port},
            daemon=True,
        )
        fastapi_thread.start()

        # 等待 FastAPI 就绪
        if not wait_for_fastapi(f"http://127.0.0.1:{port}"):
            print("[错误] FastAPI 服务启动超时！")
            sys.exit(1)

    # 创建桌面窗口
    import webview
    window = create_window(dev_mode=dev_mode, port=port)

    # 启动 pywebview 事件循环（阻塞，直到所有窗口关闭）
    webview.start(debug=dev_mode)

    # 清理并退出
    cleanup_and_exit()


def _global_except_hook(exctype, value, tb):
    """全局异常处理：确保未捕获的异常写入日志"""
    import traceback
    print("[FATAL] 未捕获的异常：", file=sys.stderr)
    traceback.print_exception(exctype, value, tb, file=sys.stderr)
    # 如果是打包后的环境，暂停一下让用户看到错误信息
    if getattr(sys, "frozen", False):
        import time
        time.sleep(10)


if __name__ == "__main__":
    # 设置全局异常处理
    sys.excepthook = _global_except_hook
    try:
        main()
    except Exception as e:
        import traceback
        print(f"[FATAL] main() 启动失败：{e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        if getattr(sys, "frozen", False):
            import time
            time.sleep(10)
        sys.exit(1)