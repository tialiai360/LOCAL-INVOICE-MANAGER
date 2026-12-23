@echo off
setlocal EnableExtensions
if /i not "%~1"=="__RUN_COPY__" goto BOOTSTRAP
goto RUN

:BOOTSTRAP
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

:RUN
set "PROJECT_DIR=%~2"
if "%PROJECT_DIR%"=="" set "PROJECT_DIR=%CD%"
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
if not exist ".git" (
  echo [ERROR] This folder is not a Git repository.
  goto FAILED
)
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Missing .venv. Run scripts\install_windows.bat first.
  goto FAILED
)

for /f "delims=" %%i in ('git branch --show-current') do set "BRANCH=%%i"
if not "%BRANCH%"=="main" (
  echo [STOP] Current branch is "%BRANCH%", not main.
  goto FAILED
)

git status --porcelain --untracked-files=all | findstr /v /x /c:"?? SYNC_FROM_GITHUB.bat" >nul
if not errorlevel 1 goto LOCAL_CHANGES

echo [1/3] Fetching GitHub...
git fetch origin
if errorlevel 1 goto FAILED

echo.
echo [2/3] Updating source...
git pull --ff-only origin main
if errorlevel 1 goto FAILED

echo.
echo [3/3] Starting application...
echo If port 8765 is already in use, close the old server window first.
start "LOCAL INVOICE MANAGER" /D "%PROJECT_DIR%" "%PROJECT_DIR%\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765

echo.
echo [OK] Update completed. The server start command was sent.
echo Open http://127.0.0.1:8765 after the server window appears.
timeout /t 3 >nul
echo.
pause
exit /b 0

:LOCAL_CHANGES
echo [STOP] Local changes or untracked files were found.
echo Nothing was overwritten. Back up or commit the changes, then retry.
goto FAILED

:FAILED
echo.
echo [FAILED] Sync or startup did not complete. No local work was forcibly deleted.
pause
exit /b 1
