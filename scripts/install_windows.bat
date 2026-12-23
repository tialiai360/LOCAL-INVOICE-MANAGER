@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

echo ================================================
echo   LOCAL INVOICE MANAGER - WINDOWS INSTALLER
echo ================================================
echo.

where py >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python Launcher was not found.
  echo Install Python 3.12 x64 and enable the Python Launcher.
  pause
  exit /b 1
)

py -3.12 -c "import sys,struct; print('Python:',sys.version); print('Architecture:',struct.calcsize('P')*8,'bit'); raise SystemExit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')*8==64 else 1)"
if errorlevel 1 (
  echo [ERROR] Python 3.12 x64 is required. No environment was changed.
  pause
  exit /b 1
)

if not exist "D:\LOCAL_INVOICE_MANAGER" mkdir "D:\LOCAL_INVOICE_MANAGER"
if errorlevel 1 (
  echo [ERROR] Cannot create D:\LOCAL_INVOICE_MANAGER.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto FAILED
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 goto FAILED

python -c "import sys,struct; raise SystemExit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')*8==64 else 1)"
if errorlevel 1 (
  echo [ERROR] Existing .venv is not Python 3.12 x64.
  echo Rename or remove .venv, then run this installer again.
  pause
  exit /b 1
)

python -m pip install --upgrade pip
if errorlevel 1 goto FAILED
python -m pip install -r requirements.txt
if errorlevel 1 goto FAILED
python -m playwright install chromium
if errorlevel 1 goto FAILED

echo.
echo [OK] Installation completed.
echo Run scripts\start.bat to launch the application.
pause
exit /b 0

:FAILED
echo.
echo [ERROR] Installation failed. Review the error above.
pause
exit /b 1
