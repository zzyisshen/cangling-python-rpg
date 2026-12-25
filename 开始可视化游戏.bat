@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal
set "PYW="
for %%i in (pythonw.exe) do set "PYW=%%~$PATH:i"
if not defined PYW (
    for %%i in (python.exe) do if not defined PYW set "PYW=%%~$PATH:i"
)
if not defined PYW if exist "C:\Users\zhangzhiyuan\AppData\Local\Programs\Python\Python315\pythonw.exe" set "PYW=C:\Users\zhangzhiyuan\AppData\Local\Programs\Python\Python315\pythonw.exe"
if not defined PYW (
    echo 未找到 Python，请先安装 Python 3.10 或更高版本并勾选 Add to PATH。
    pause
    exit /b 1
)
start "苍灵神域·试炼编年史" "%PYW%" "%~dp0game_gui.py"
endlocal
