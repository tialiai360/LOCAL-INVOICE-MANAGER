@echo off
setlocal
set "PROJECT=%~dp0.."
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut((Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\Local Invoice Manager.lnk')); $s.TargetPath=Join-Path '%PROJECT%' 'scripts\start.bat'; $s.WorkingDirectory='%PROJECT%'; $s.WindowStyle=7; $s.Save()"
echo Da bat tu khoi dong cung Windows khi dang nhap.
pause
