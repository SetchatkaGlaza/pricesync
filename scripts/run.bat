@echo off
REM PriceSync launcher for Windows. Double-click or run: scripts\run.bat [--build]
REM This file is ASCII-only with CRLF line endings on purpose (cmd.exe breaks on UTF-8/LF).
setlocal EnableExtensions
cd /d "%~dp0.."
set "ROOT=%CD%"
set "VENV=%ROOT%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

REM --- 1. Virtual environment -------------------------------------------------
if exist "%PY%" (
  "%PY%" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
  if errorlevel 1 (
    echo [*] Existing .venv is broken or too old, recreating it
    rmdir /s /q "%VENV%"
  )
)
if exist "%PY%" goto venv_ok

set "BASEPY="
for %%V in (3.13 3.12 3.11 3.14 3) do (
  if not defined BASEPY (
    py -%%V -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "BASEPY=py -%%V"
  )
)
if not defined BASEPY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "BASEPY=python"
)
if not defined BASEPY (
  echo.
  echo [!] Python 3.11 or newer was not found.
  echo     Install it from https://www.python.org/downloads/
  echo     and tick "Add python.exe to PATH" in the installer, then run this file again.
  echo.
  pause
  exit /b 1
)
echo [*] Creating virtual environment .venv using: %BASEPY%
%BASEPY% -m venv "%VENV%"
if not exist "%PY%" (
  echo [!] Could not create .venv
  pause
  exit /b 1
)
if exist "%VENV%\.deps-ok" del "%VENV%\.deps-ok"
:venv_ok

REM --- 2. Dependencies --------------------------------------------------------
if exist "%VENV%\.deps-ok" goto deps_ok
echo [*] Installing Python packages (first run only, 1-2 minutes)
"%PY%" -m pip install --disable-pip-version-check -q --upgrade pip
"%PY%" -m pip install --disable-pip-version-check -q -r backend\requirements-dev.txt
if errorlevel 1 (
  echo [!] pip install failed. Check your internet connection and run this file again.
  pause
  exit /b 1
)
echo ok> "%VENV%\.deps-ok"
:deps_ok

REM --- 3. Frontend (already built, rebuild only on --build) ------------------
set "NEEDBUILD="
if /i "%~1"=="--build" set "NEEDBUILD=1"
if not exist "backend\app\web\index.html" set "NEEDBUILD=1"
if not defined NEEDBUILD goto build_ok
where npm >nul 2>&1
if errorlevel 1 (
  echo [!] Node.js 20+ is required to rebuild the frontend: https://nodejs.org/
  pause
  exit /b 1
)
echo [*] Building frontend
pushd frontend
call npm install --no-audit --no-fund
if errorlevel 1 ( popd & pause & exit /b 1 )
call npm run build
if errorlevel 1 ( popd & pause & exit /b 1 )
popd
:build_ok

REM --- 4. Settings from .env (optional) --------------------------------------
if exist ".env" (
  for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"
)
if not defined PORT set "PORT=8000"

REM --- 5. Start --------------------------------------------------------------
echo.
echo   PriceSync:        http://localhost:%PORT%
echo   Login/password:   admin / admin123
echo   API docs:         http://localhost:%PORT%/docs
echo   1C exchange:      http://localhost:%PORT%/api/1c/exchange  (1c / 1c-exchange)
echo   Stop:             Ctrl+C or close this window
echo.
start "" /min cmd /c "timeout /t 5 /nobreak >nul & start http://localhost:%PORT%/"
cd backend
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
echo.
echo [!] Server stopped. If you see "address already in use", port %PORT% is busy:
echo     run  set PORT=8010  and then  scripts\run.bat  from the same window.
pause
