# -*- mode: python ; coding: utf-8 -*-
"""
爱直播 Windows 桌面程序 - PyInstaller 打包配置

用法：
  pyinstaller aizhibo_desktop.spec

输出（文件夹模式）：
  dist/爱直播/爱直播.exe   （包含所有依赖的文件夹）
  build/                   （临时构建文件，可删除）

诊断：
  如果双击 exe 没反应，查看 dist/爱直播/logs/ 下的日志文件
"""

from PyInstaller.building.build_main import Analysis, PYZ, EXE, COLLECT
import sys
import os

# ---------------------------------------------------------------------------
# 路径
# ---------------------------------------------------------------------------
basedir = os.path.abspath(SPECPATH)   # aizhibo_desktop/ 目录
web_dir = os.path.join(basedir, "web")          # 前端静态文件
# aizhibo_service/ 是独立项目，位于 aizhibo_desktop/ 的同级目录
aizhibo_svc_dir = os.path.abspath(os.path.join(basedir, "..", "aizhibo_service"))

# PyInstaller pathex：必须包含 aizhibo_service/ 的绝对路径
# 这样 PyInstaller 静态分析时才能找到 aizhibo_service 中的模块
pathex_paths = [basedir, aizhibo_svc_dir]
print(f"[spec] pathex = {pathex_paths}")
print(f"[spec] aizhibo_svc_dir exists: {os.path.exists(aizhibo_svc_dir)}")

# ---------------------------------------------------------------------------
# 数据文件（打包进 exe）
#   datas 格式：(源路径, 目标目录)
# ---------------------------------------------------------------------------
datas = []

# ---- 前端 web/ 目录（前端构建产物）----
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

# ---- config.json（默认配置）----
config_file = os.path.join(basedir, "config.json")
if os.path.exists(config_file):
    datas.append((config_file, "."))
    print("[spec] 已添加 config.json")

# ---- aizhibo_service/ 的 .py 文件作为数据文件打包 ----
# 现在 aizhibo_service 是 Python 包（有 __init__.py），
# 包含 cloud/ 和 local/ 两个子模块。
# 我们将 aizhibo_service/ 整个目录打包到 exe 的 aizhibo_service/ 子目录下
if os.path.exists(aizhibo_svc_dir):
    svc_py_count = 0
    for root, dirs, files in os.walk(aizhibo_svc_dir):
        # 跳过 __pycache__、.git 等
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for f in files:
            if (f.endswith(".py") or f.endswith(".yaml") or 
                f.endswith(".yml") or f.endswith(".json") or
                f == "__init__.py"):
                full = os.path.join(root, f)
                rel = os.path.relpath(full, aizhibo_svc_dir)
                # 打包到 aizhibo_service/ 子目录
                target_dir = os.path.join("aizhibo_service", os.path.dirname(rel)) if os.path.dirname(rel) else "aizhibo_service"
                datas.append((full, target_dir))
                svc_py_count += 1
    print(f"[spec] 已添加 aizhibo_service/ 目录，共 {svc_py_count} 个文件")
    print(f"[spec] 包含 cloud/ 和 local/ 子模块")
else:
    print(f"[spec] 警告：aizhibo_service/ 目录不存在：{aizhibo_svc_dir}")

# ---------------------------------------------------------------------------
# Runtime Hook：在打包后的 exe 运行时，将 aizhibo_service/ 加入 sys.path
# ---------------------------------------------------------------------------
runtime_hook = os.path.join(basedir, "_pyinstaller_hook.py")
runtime_hook_content = '''
# -*- coding: utf-8 -*-
"""PyInstaller runtime hook：将 aizhibo_service/ 加入 sys.path
支持 cloud/ 和 local/ 子模块
"""
import sys
import os

# 如果是打包后的环境，将 aizhibo_service/ 目录加入 sys.path
if hasattr(sys, '_MEIPASS'):
    svc_path = os.path.join(sys._MEIPASS, 'aizhibo_service')
else:
    # 开发环境或文件夹模式：使用 exe 同级目录的 aizhibo_service/
    svc_path = os.path.join(os.path.dirname(sys.executable), 'aizhibo_service')

if os.path.exists(svc_path):
    if svc_path not in sys.path:
        sys.path.insert(0, svc_path)
        print(f"[runtime_hook] 已添加 aizhibo_service 路径：{svc_path}")
    
    # 同时添加 cloud/ 和 local/ 子目录到 sys.path（确保子模块可导入）
    for sub_dir in ['cloud', 'local', 'cloud/api', 'cloud/ws', 'cloud/models', 'cloud/utils',
                   'local/api', 'local/ws', 'local/recorder', 'local/danmaku', 'local/db', 'local/utils']:
        full_path = os.path.join(svc_path, sub_dir)
        if os.path.exists(full_path) and full_path not in sys.path:
            sys.path.insert(0, full_path)
else:
    print(f"[runtime_hook] 警告：aizhibo_service 路径不存在：{svc_path}")
'''

# 写入临时 hook 文件（让 PyInstaller 将其编译进 exe）
with open(runtime_hook, "w", encoding="utf-8") as f:
    f.write(runtime_hook_content)
print(f"[spec] 已生成 runtime hook：{runtime_hook}")

# ---------------------------------------------------------------------------
# 隐藏导入（PyInstaller 无法自动分析的模块）
# ---------------------------------------------------------------------------
hiddenimports = [
    # ---- FastAPI / Uvicorn ----
    "uvicorn",
    "uvicorn.lifespan",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.websockets",
    "uvicorn.workers",
    "uvicorn.main",
    "fastapi",
    "fastapi.routing",
    "fastapi.dependencies",
    "fastapi.applications",
    "starlette",
    "starlette.routing",
    "starlette.applications",
    "starlette.responses",
    "starlette.staticfiles",
    # ---- Pydantic ----
    "pydantic",
    "pydantic_settings",
    # ---- SQLAlchemy ----
    "sqlalchemy",
    "sqlalchemy.engine",
    "sqlalchemy.orm",
    "pymysql",
    # ---- Loguru ----
    "loguru",
    # ---- HTTPX ----
    "httpx",
    "httpx._transports.asgi",
    # ---- JWT ----
    "jose",
    "jose.jwt",
    "python_jose",
    "python_jose.jwt",
    # ---- WebSocket (websockets 库) ----
    "websockets",
    "websockets.client",
    "websockets.server",
    # ---- pywebview ----
    "webview",
    "webview.platforms",
    "webview.platforms.winforms",
    "webview.platforms.win32",
    "webview.js",
    "webview.js.css",
    # ---- pystray（系统托盘）----
    "pystray",
    "pystray._util",
    "pystray._base",
    "pystray._win32",
    # ---- Pillow（托盘图标）----
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFont",
    # ---- aizhibo_service 内部模块（云端 + 本地）----
    # 云端模块（部署在 ECS，但客户端打包时也需包含）
    "cloud",
    "cloud.main",
    "cloud.config",
    "cloud.api",
    "cloud.api.auth",
    "cloud.api.wechat",
    "cloud.api.webhook",
    "cloud.ws",
    "cloud.ws.manager",
    "cloud.ws.server",
    "cloud.ws.protocol",
    # 本地模块（客户端核心）
    "local",
    "local.main",
    "local.config",
    "local.api",
    "local.api.record",
    "local.api.danmaku",
    "local.api.analysis",
    "local.api.session",
    "local.recorder",
    "local.recorder.ffmpeg",
    "local.ws",
    "local.ws.client",
    "local.ws.protocol",
    "local.db",
    "local.db.sqlite_db",
    # 保留原有模块（向后兼容）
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
    runtime_hooks=[runtime_hook],        # 使用自定义 runtime hook
    excludes=[
        # 排除不需要的模块以减小体积
        "pytest",
        "testing",
        "unittest",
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

# ---------------------------------------------------------------------------
# COLLECT（单文件夹模式，推荐，启动更快）
# ---------------------------------------------------------------------------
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
