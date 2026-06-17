@echo off
REM ===================================================================
REM  爱直播 - Windows EXE 打包脚本
REM  双击运行即可，需先安装 Python 3.10+ 和 PyInstaller
REM ===================================================================

setlocal EnableDelayedExpansion

set "APP_NAME=爱直播"
set "DIST_DIR=%~dp0dist"
set "BUILD_DIR=%~dp0build"

echo ==========
echo   %APP_NAME% - Windows 打包脚本
echo ==========

REM ---- 检查 Python ----
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+
    echo 下载地址：https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/5] 检查 Python ... OK

REM ---- 安装依赖 ----
echo [2/5] 安装 Python 依赖包...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络或手动安装
    pause
    exit /b 1
)

echo [3/5] 检查前端 web/ 目录...
if not exist "%~dp0web\index.html" (
    echo [警告] web\index.html 不存在！
    echo 请先运行 build_frontend.bat 构建前端，或手动将前端产物放到 web/ 目录
    echo.
    set /p continue="是否继续（前端将无法访问）？[y/N]: "
    if /i not "!continue!"=="y" (
        echo 已取消
        pause
        exit /b 0
    )
)

echo [4/5] 执行 PyInstaller 打包...
python -m PyInstaller aizhibo_desktop.spec --clean
if errorlevel 1 (
    echo [错误] PyInstaller 打包失败
    pause
    exit /b 1
)

echo [5/5] 打包完成！
echo.
echo 输出目录：%DIST_DIR%\%APP_NAME%\
echo 主程序：%DIST_DIR%\%APP_NAME%\%APP_NAME%.exe
echo.
echo ==========
echo  打包成功！可以将 %APP_NAME% 文件夹分发给用户
echo ==========
echo.
pause
