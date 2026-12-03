@echo off
REM PriceSync backend tests: scripts\test.bat  (run scripts\run.bat once first to create .venv)
REM ASCII-only, CRLF line endings on purpose.
setlocal
cd /d "%~dp0..\backend"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
if not exist "..\.venv\Scripts\python.exe" (
  echo [!] .venv not found. Run scripts\run.bat once first, it installs everything.
  pause
  exit /b 1
)
"..\.venv\Scripts\python.exe" -m pytest -p no:cacheprovider %*
pause
