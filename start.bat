@echo off
echo ========================================
echo  美团本地场景短时活动规划与执行 Agent
echo ========================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    py --version >nul 2>&1
    if errorlevel 1 (
        echo [错误] 未检测到 Python，请安装 Python 3.10+ 并添加到 PATH
        pause
        exit /b 1
    )
    py "%~dp0demo.py"
) else (
    python "%~dp0demo.py"
)
pause
