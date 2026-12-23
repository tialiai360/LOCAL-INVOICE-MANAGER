@echo off
setlocal
cd /d "%~dp0\.."
where git >nul 2>nul || (echo Chua cai Git for Windows. & pause & exit /b 1)
git rev-parse --is-inside-work-tree >nul 2>nul || (echo Thu muc nay chua duoc clone tu GitHub. Hay clone repository truoc. & pause & exit /b 1)
for /f %%b in ('git branch --show-current') do set "BRANCH=%%b"
if "%BRANCH%"=="" (echo Khong xac dinh duoc branch. & pause & exit /b 1)
echo === Kiem tra thay doi ===
git status --short
 echo.
echo Quy trinh dong bo: commit thay doi truoc, sau do pull --rebase va push.
git diff --quiet
if errorlevel 1 (
  echo Co thay doi chua commit. Khong tu dong commit de tranh dua nham du lieu len GitHub.
  echo Hay xem git status, git add cac file ma nguon can thiet, git commit, roi chay lai.
  pause
  exit /b 2
)
git pull --rebase origin %BRANCH%
if errorlevel 1 (echo Pull/rebase that bai. Giai quyet conflict thu cong, khong force push. & pause & exit /b 3)
git push origin %BRANCH%
if errorlevel 1 (echo Push that bai. Kiem tra quyen GitHub va branch. & pause & exit /b 4)
echo Dong bo thanh cong: %BRANCH%
pause
