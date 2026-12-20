@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (
    echo Jalankan setup.bat dahulu.
    pause
    exit /b 1
)
.venv\Scripts\python.exe main.py --open
set "EXITCODE=%ERRORLEVEL%"
pause
exit /b %EXITCODE%
