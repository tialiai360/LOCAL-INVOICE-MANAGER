@echo off
setlocal
cd /d "%~dp0\.."
if not exist "D:\LOCAL_INVOICE_MANAGER" mkdir "D:\LOCAL_INVOICE_MANAGER"
py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
 echo.
echo Cai dat hoan tat. Chay scripts\start.bat de mo ung dung.
pause
