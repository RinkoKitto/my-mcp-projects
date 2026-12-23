@echo off
setlocal
cd /d "%~dp0"
echo DesktopConnect - local Python 3.14 environment
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
echo Ready. Run Start-DC.cmd.
pause
exit /b 0
:failed
echo Setup failed. Check Python and PyPI network access.
pause
exit /b 1
