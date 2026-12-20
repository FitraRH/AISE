@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (
    echo Jalankan setup.bat dahulu.
    pause
    exit /b 1
)
if not exist hasil mkdir hasil
.venv\Scripts\python.exe -m unittest -v > hasil\unit.txt 2>&1
set "EXITCODE=%ERRORLEVEL%"
type hasil\unit.txt
if not "%EXITCODE%"=="0" (
    pause
    exit /b %EXITCODE%
)
.venv\Scripts\python.exe evaluate.py
set "EXITCODE=%ERRORLEVEL%"
pause
exit /b %EXITCODE%
