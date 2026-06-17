# -*- mode: python ; coding: utf-8 -*-
"""
爱直播 Windows 桌面程序 - PyInstaller 打包配置

用法：
  pyinstaller aizhibo_desktop.spec

输出：
  dist/爱直播.exe   （单文件，包含所有依赖）
  build/               （临时构建文件，可删除）
"""

from PyInstaller.building.build_main import Analysis, PYZ, EXE, COLLECT
from PyInstaller.building.datastruct import TOC
import sys
import os

# ---------------------------------------------------------------------------
# 路径
# ---------------------------------------------------------------------------
basedir = os.path.abspath(SPECPATH)   # aizhibo_desktop/ 目录
web_dir = os.path.join(basedir, "web")          # 前端静态文件
data_dir = os.path.join(basedir, "data")         # 数据目录（构建时不打包，运行时创建）
# aizhibo_service/ 是独立项目，位于 aizhibo_desktop/ 的同级目录
aizhibo_svc_dir = os.path.abspath(os.path.join(basedir, "..", "aizhibo_service"))

# PyInstaller pathex：必须包含 aizhibo_service/ 的绝对路径
# 否则 PyInstaller 静态分析时找不到 aizhibo_service 中的模块
pathex_paths = [basedir, aizhibo_svc_dir]
print(f"[spec] pathex = {pathex_paths}")

# ---------------------------------------------------------------------------
# 数据文件（打包进 exe）
#   datas 格式：(源路径, 目标目录)
# ---------------------------------------------------------------------------
datas = []

# 前端 web/ 目录（前端构建产物）
if os.path.exists(web_dir):
    for root, dirs, files in os.walk(web_dir):
        for f in files:
            full = os.path.join(root, f)
            # 目标路径相对于 exe 运行目录
            rel = os.path.relpath(full, basedir)
            datas.append((full, os.path.dirname(rel)))
    print(f"[spec] 已添加 web/ 目录，共 {len(datas)} 个文件")
else:
    print(f"[spec] 警告：web/ 目录不存在：{web_dir}")

# config.json（如果存在，打包默认配置）
config_file = os.path.join(basedir, "config.json")
if os.path.exists(config_file):
    datas.append((config_file, "."))
    print("[spec] 已添加 config.json")

# ---------------------------------------------------------------------------
# 隐藏导入（PyInstaller 无法自动分析的模块）
# ---------------------------------------------------------------------------
hiddenimports = [
    # FastAPI / Uvicorn
    "uvicorn",
    "uvicorn.lifespan",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.websockets",
    "uvicorn.workers",
    "fastapi",
    "fastapi.routing",
    "fastapi.dependencies",
    "starlette",
    "starlette.routing",
    # Pydantic
    "pydantic",
    "pydantic_settings",
    # SQLAlchemy
    "sqlalchemy",
    "sqlalchemy.engine",
    "sqlalchemy.orm",
    "pymysql",
    # Loguru
    "loguru",
    # HTTPX
    "httpx",
    # JWT
    "jose",
    "python_jose",
    "python_jose.jwt",
    # mitmproxy（可选，不需要可以注释掉以减小体积）
    # "mitmproxy",
    # "mitmproxy.tools.main",
    # "mitmproxy.controller",
    # "mitmproxy.options",
    # "mitmproxy.proxy.server",
    # Playwright（可选）
    # "playwright",
    # "playwright.async_api",
    # pywebview
    "webview",
    "webview.platforms",
    "webview.platforms.winforms",
    "webview.platforms.win32",
    "webview.js",
    "webview.js.css",
    # pystray（系统托盘）
    "pystray",
    "pystray._util",
    "pystray._base",
    # Pillow（托盘图标）
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFont",
    # aizhibo_service 内部模块（独立项目，位于 basedir/../aizhibo_service/）
    # 注意：aizhibo_service/ 不是 Python 包（无 __init__.py），
    # 其根目录下的 .py 文件需作为顶层模块单独列出
    "aizhibo_service.main",
    "aizhibo_service.config",
    "aizhibo_service.database",
    "aizhibo_service.proxy_manager",
    "aizhibo_service.recorder",
    "aizhibo_service.sniffer",
    "aizhibo_service.analysis_service",
    "aizhibo_service.asr_service",
    "aizhibo_service.analyzer_adapter",
    "aizhibo_service.wechat_finder",
    "aizhibo_service.wechat_api",
    "aizhibo_service.wechat_crypto",
    "aizhibo_service.config_api",
    # aizhibo_service/ 根目录下的模块（非包，直接作为顶层模块）
    "main",
    "config",
    "database",
    "proxy_manager",
    "recorder",
    "sniffer",
    "analysis_service",
    "asr_service",
    "analyzer_adapter",
    "wechat_finder",
    "wechat_api",
    "wechat_crypto",
    "config_api",
]

# ---------------------------------------------------------------------------
# Analysis（主分析步骤）
# ---------------------------------------------------------------------------
a = Analysis(
    [os.path.join(basedir, "main.py")],   # 入口文件
    pathex=pathex_paths,                 # 额外搜索路径（包含 aizhibo_service/）
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 排除不需要的模块以减小体积
        "pytest",
        "testing",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

# ---------------------------------------------------------------------------
# EXE（生成 exe 文件）
# ---------------------------------------------------------------------------
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="爱直播",                # exe 文件名
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,                   # Windows 上建议 False
    upx=True,                      # 使用 UPX 压缩（如果已安装）
    upx_exclude=[],
    runtime_tmpdir=None,           # None = %TEMP%
    console=False,                 # ★ 重要：False = 无控制台窗口（GUI 模式）
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon=os.path.join(basedir, "icon.ico"),  # 可选：程序图标
)

# 单文件夹模式（推荐，启动更快）
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="爱直播",
)
