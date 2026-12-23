@echo off
setlocal
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" (echo Chua cai dat. Hay chay install_windows.bat & pause & exit /b 1)
set LOCAL_INVOICE_ROOT=D:\LOCAL_INVOICE_MANAGER
start "Local Invoice Manager" http://127.0.0.1:8765
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
