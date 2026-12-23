@echo off
setlocal EnableExtensions

rem Chay tu ban sao tam de git pull co the cap nhat chinh file nay.
if /i "%~1"=="__RUN_COPY__" goto RUN
set "LIM_RUNNER=%TEMP%\LIM_SYNC_%RANDOM%_%RANDOM%.bat"
copy /y "%~f0" "%LIM_RUNNER%" >nul || (echo [LOI] Khong tao duoc ban sao tam. & pause & exit /b 1)
call "%LIM_RUNNER%" __RUN_COPY__ "%~dp0"
set "LIM_RESULT=%ERRORLEVEL%"
del "%LIM_RUNNER%" >nul 2>&1
exit /b %LIM_RESULT%

:RUN
cd /d "%~2" || goto FAILED
title LOCAL INVOICE MANAGER - Stop, Sync, Start

where git >nul 2>&1 || (echo [LOI] Chua cai Git. & goto FAILED)
if not exist ".git" (echo [LOI] Thu muc nay khong phai repository Git. & goto FAILED)
if not exist ".venv\Scripts\python.exe" (echo [LOI] Chua cai dat. Hay chay scripts\install_windows.bat & goto FAILED)

echo [1/3] Dung app cu...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ids=@(Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); foreach($i in $ids){ $p=Get-CimInstance Win32_Process -Filter ('ProcessId='+$i); if(-not $p -or $p.CommandLine -notmatch 'app\.main:app'){ exit 1 }; taskkill /PID $i /T /F | Out-Null }; exit 0"
if errorlevel 1 (echo [LOI] Khong dung duoc: cong 8765 co the dang bi chuong trinh khac dung. & goto FAILED)

echo [2/3] Dong bo ma nguon...
call :SYNC
if errorlevel 1 echo [CANH BAO] Khong dong bo duoc. App se chay bang ban dang co tren may.

echo [3/3] Khoi dong app...
if not defined LOCAL_INVOICE_ROOT set "LOCAL_INVOICE_ROOT=D:\LOCAL_INVOICE_MANAGER"
start "LOCAL INVOICE MANAGER SERVER" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765"
for /l %%i in (1,1,30) do (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
    if not errorlevel 1 goto READY
    timeout /t 1 /nobreak >nul
)
echo [LOI] App chua phan hoi. Xem loi trong cua so LOCAL INVOICE MANAGER SERVER.
goto FAILED

:READY
start "" "http://127.0.0.1:8765"
echo [OK] App da chay: http://127.0.0.1:8765
timeout /t 5 >nul
exit /b 0

:SYNC
set "BRANCH="
for /f "delims=" %%i in ('git branch --show-current') do set "BRANCH=%%i"
if /i not "%BRANCH%"=="main" (echo Nhanh hien tai khong phai main. & exit /b 1)
rem Rieng file sync bi sua thi cat vao stash, cac file khac duoc giu nguyen.
git diff --quiet -- SYNC_FROM_GITHUB.bat || git stash push -m "sync-bat" -- SYNC_FROM_GITHUB.bat
git diff --quiet || (git status --short & echo Co file da sua chua commit. & exit /b 1)
git diff --cached --quiet || (git status --short & echo Co file da stage chua commit. & exit /b 1)
set "OLD_HEAD="
for /f %%h in ('git rev-parse HEAD') do set "OLD_HEAD=%%h"
git pull --ff-only origin main || exit /b 1
git diff --quiet %OLD_HEAD% HEAD -- requirements.txt && exit /b 0
echo Thu vien thay doi, dang cai dat...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
exit /b %ERRORLEVEL%

:FAILED
pause
exit /b 1
