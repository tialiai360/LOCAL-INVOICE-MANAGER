@echo off
setlocal
cd /d "%~dp0\.."
where git >nul 2>nul || (echo Hay cai Git for Windows truoc. & pause & exit /b 1)
if not exist .git (git init -b main)
set /p REMOTE=Nhap URL repository private (https://github.com/OWNER/LOCAL-INVOICE-MANAGER.git):
if "%REMOTE%"=="" (echo Chua nhap URL. & pause & exit /b 1)
git remote get-url origin >nul 2>nul
if errorlevel 1 (git remote add origin "%REMOTE%") else (git remote set-url origin "%REMOTE%")
git add .
git status --short
echo Kiem tra danh sach tren. Dam bao khong co hoa don, XML, PDF, database, .env hoac thong tin dang nhap.
set /p OK=Nhap YES de commit va push ma nguon:
if /I not "%OK%"=="YES" (echo Da huy. & pause & exit /b 2)
git commit -m "Initial Local Invoice Manager source"
git push -u origin main
pause
