#!/usr/bin/env bash
# ===================================================================
#  爱直播 - Linux/Mac 打包脚本
#  用法：bash build_exe.sh
# ===================================================================

set -e

APP_NAME="爱直播"
BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
DIST_DIR="${BASE_DIR}/dist"
BUILD_DIR="${BASE_DIR}/build"

echo "============================================"
echo "  ${APP_NAME} - Linux/Mac 打包脚本"
echo "============================================"

# ---- 检查 Python ----
echo "[1/4] 检查 Python..."
python3 --version >/dev/null 2>&1 || {
    echo "[错误] 未检测到 python3，请先安装 Python 3.10+"
    exit 1
}
echo "       Python $(python3 --version 2>&1)"

# ---- 安装依赖 ----
echo "[2/4] 安装 Python 依赖..."
python3 -m pip install --upgrade pip
python3 -m pip install -r "${BASE_DIR}/requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
echo "       依赖安装完成"

# ---- 检查前端 ----
echo "[3/4] 检查前端 web/ 目录..."
if [ ! -f "${BASE_DIR}/web/index.html" ]; then
    echo "[警告] web/index.html 不存在！"
    echo "        请先运行：python3 ../build_frontend.py"
    read -p "         是否继续（前端将无法访问）？[y/N] " confirm
    if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
        echo "已取消"
        exit 0
    fi
fi

# ---- 执行 PyInstaller ----
echo "[4/4] 执行 PyInstaller 打包..."
python3 -m PyInstaller aizhibo_desktop.spec --clean

echo ""
echo "============================================"
echo "  打包完成！"
echo "  输出目录：${DIST_DIR}/${APP_NAME}/"
echo "  主程序：${DIST_DIR}/${APP_NAME}/${APP_NAME}"
echo "============================================"
