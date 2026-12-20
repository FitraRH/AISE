@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if exist .venv\Scripts\python.exe goto install
py -3.12 -m venv .venv
if not errorlevel 1 goto install
python -m venv .venv
if errorlevel 1 goto failed
:install
.venv\Scripts\python.exe -c "import sys; sys.exit(0 if sys.version_info >= (3,11) and sys.maxsize > 2**32 else 1)"
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe setup.py
if errorlevel 1 goto failed
echo Setup complete. Jalankan run.bat.
pause
exit /b 0
:failed
echo Periksa pesan di atas, Python 3.12 x64, koneksi, dan sisa ruang disk. Ulangi persiapan.
pause
exit /b 1
