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
if errorlevel 1 goto FAILED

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
if /i not "%BRANCH%"=="main" (
    echo [STOP] Current branch is "%BRANCH%", not main.
    goto FAILED
)

echo [CHECK] Checking tracked local changes...
git diff --quiet
if errorlevel 1 goto LOCAL_CHANGES
git diff --cached --quiet
if errorlevel 1 goto LOCAL_CHANGES

echo [INFO] Untracked local files are preserved and do not block sync.
echo [INFO] If an incoming Git file conflicts with one, Git will stop safely.

echo.
echo [1/3] Fetching GitHub...
git fetch origin
if errorlevel 1 goto FAILED

echo.
echo [2/3] Updating source...
git pull --ff-only origin main
if errorlevel 1 (
    echo [ERROR] Fast-forward update failed. Local files were not forcibly changed.
    goto FAILED
)

echo.
echo [3/3] Checking application on port 8765...

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ErrorActionPreference='SilentlyContinue'; try { $r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1"

if not errorlevel 1 goto APP_ALREADY_RUNNING

netstat -ano | findstr /r /c:":8765 .*LISTENING" >nul
if not errorlevel 1 (
    echo [ERROR] Port 8765 is occupied, but it is not responding as LOCAL INVOICE MANAGER.
    echo The existing process was NOT terminated.
    echo Check it with: netstat -ano ^| findstr :8765
    goto FAILED
)

echo [START] Launching LOCAL INVOICE MANAGER...
start "LOCAL INVOICE MANAGER SERVER" /D "%PROJECT_DIR%" "%PROJECT_DIR%\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765

echo [WAIT] Waiting for application startup...
for /l %%i in (1,1,20) do (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
     "$ErrorActionPreference='SilentlyContinue'; try { $r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
    if not errorlevel 1 goto APP_READY
    timeout /t 1 /nobreak >nul
)
echo [ERROR] Server did not respond to /api/health within 20 seconds.
echo Check the LOCAL INVOICE MANAGER SERVER window for errors.
goto FAILED

:APP_ALREADY_RUNNING
echo [OK] LOCAL INVOICE MANAGER is already running.
goto OPEN_BROWSER

:APP_READY
echo [OK] Server health check passed.

:OPEN_BROWSER
echo.
echo [OK] Sync and startup completed.
echo URL: http://127.0.0.1:8765
start "" "http://127.0.0.1:8765"
echo.
pause
exit /b 0

:LOCAL_CHANGES
echo.
echo [STOP] Tracked local changes were found.
echo No local changes were overwritten.
echo Run git status --short to inspect and back up or commit them.
goto FAILED

:FAILED
echo.
echo [FAILED] Sync or startup did not complete.
echo No local work was forcibly deleted.
pause
exit /b 1
