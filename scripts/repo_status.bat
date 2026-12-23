@echo off
cd /d "%~dp0\.."
where git >nul 2>nul || (echo Chua cai Git for Windows. & pause & exit /b 1)
git status -sb
git remote -v
git log -5 --oneline
pause
