@echo off
setlocal EnableExtensions
title LOCAL INVOICE MANAGER - Sync from GitHub
cd /d "%~dp0"

echo ================================================
echo   LOCAL INVOICE MANAGER - SYNC FROM GITHUB
echo ================================================
echo.

where git >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Git is not installed or not in PATH.
  pause
  exit /b 1
)

if not exist ".git" (
  echo [ERROR] This folder is not a Git repository.
  pause
  exit /b 1
)

for /f "delims=" %%i in ('git branch --show-current') do set "BRANCH=%%i"
if not "%BRANCH%"=="main" (
  echo [STOP] Current branch is "%BRANCH%", not main.
  echo Switch to main before syncing: git switch main
  pause
  exit /b 1
)

git diff --quiet
if errorlevel 1 goto LOCAL_CHANGES
git diff --cached --quiet
if errorlevel 1 goto LOCAL_CHANGES

for /f %%i in ('git ls-files --others --exclude-standard') do goto LOCAL_CHANGES

echo [1/2] Fetching latest changes...
git fetch origin
if errorlevel 1 (
  echo [ERROR] Fetch failed. Check network and GitHub authentication.
  pause
  exit /b 1
)

echo.
echo [2/2] Applying updates with fast-forward only...
git pull --ff-only origin main
if errorlevel 1 (
  echo.
  echo [STOP] Sync was not applied. Local and remote histories may have diverged.
  echo No local files were overwritten. Resolve the Git state, then run this file again.
  pause
  exit /b 1
)

echo.
echo [OK] Sync completed. Your local source is up to date.
pause
exit /b 0

:LOCAL_CHANGES
echo [STOP] Local changes or untracked files were found.
echo Commit, stash, or back up your work before syncing.
echo This script will not overwrite local changes.
pause
exit /b 1
