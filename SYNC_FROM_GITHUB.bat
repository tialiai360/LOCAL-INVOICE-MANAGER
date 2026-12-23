@echo off
setlocal EnableExtensions

REM Bootstrap: run a temporary copy so Git can safely update this file.
if /i not "%~1"=="__RUN_COPY__" (
  set "LIM_RUNNER=%TEMP%\LIM_SYNC_%RANDOM%_%RANDOM%.bat"
  copy /y "%~f0" "%LIM_RUNNER%" >nul
  if errorlevel 1 (
    echo [ERROR] Cannot create temporary sync runner.
    pause
    exit /b 1
  )
  call "%LIM_RUNNER%" __RUN_COPY__ "%~dp0"
  set "LIM_RESULT=%ERRORLEVEL%"
  del "%LIM_RUNNER%" >nul 2>&1
  exit /b %LIM_RESULT%
)

set "PROJECT_DIR=%~2"
cd /d "%PROJECT_DIR%"
title LOCAL INVOICE MANAGER - Sync and Start

echo ========================================================
echo   LOCAL INVOICE MANAGER - SYNC, RESTART AND START
echo ========================================================
echo.

where git >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Git is not installed or not in PATH.
  goto FAILED
)
if not exist "%PROJECT_DIR%\.git" (
  echo [ERROR] This folder is not a Git repository.
  goto FAILED
)
if not exist "%PROJECT_DIR%\.venv\Scripts\python.exe" (
  echo [ERROR] Missing .venv. Run the project installer first.
  goto FAILED
)

for /f "delims=" %%i in ('git branch --show-current') do set "BRANCH=%%i"
if not "%BRANCH%"=="main" (
  echo [STOP] Current branch is "%BRANCH%", not main.
  echo Switch to main before syncing.
  goto FAILED
)

REM Protect local work. Ignore only an untracked copy of this launcher.
git status --porcelain --untracked-files=all | findstr /v /x /c:"?? SYNC_FROM_GITHUB.bat" >nul
if not errorlevel 1 goto LOCAL_CHANGES

echo [1/4] Fetching GitHub...
git fetch origin
if errorlevel 1 (
  echo [ERROR] Fetch failed. Check network and GitHub authentication.
  goto FAILED
)

echo.
echo [2/4] Updating local source (fast-forward only)...
git pull --ff-only origin main
if errorlevel 1 (
  echo [STOP] Sync failed. Local files were not overwritten.
  goto FAILED
)

echo.
echo [3/4] Stopping an existing LOCAL INVOICE MANAGER server, if any...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='SilentlyContinue'; Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains('uvicorn app.main:app') -and $_.CommandLine.Contains('LOCAL-INVOICE-MANAGER') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

echo.
echo [4/4] Starting application at http://127.0.0.1:8765 ...
start "LOCAL INVOICE MANAGER" /D "%PROJECT_DIR%" "%PROJECT_DIR%\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765

echo.
echo [OK] Sync completed and the application start command was issued.
echo Wait a few seconds, then open http://127.0.0.1:8765
timeout /t 5 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 4; Write-Host ('[HEALTH OK] Database: ' + $r.database) -ForegroundColor Green } catch { Write-Host '[INFO] Server is starting or health check is not ready yet. Check the server window for errors.' -ForegroundColor Yellow }"
echo.
pause
exit /b 0

:LOCAL_CHANGES
echo [STOP] Local changes or untracked files were found.
echo Nothing was overwritten. Back up or commit the changes, then run this file again.
goto FAILED

:FAILED
echo.
echo [FAILED] The application was not restarted.
pause
exit /b 1
