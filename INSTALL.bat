@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto no_py
py -3.11 -m venv .venv
if errorlevel 1 goto no_py
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
 echo Installation complete. Double-click START.bat to open Clip Studio.
pause
exit /b 0
:no_py
 echo Please install 64-bit Python 3.11 from python.org with the Python launcher, then run INSTALL.bat again.
pause
exit /b 1
:fail
 echo Setup failed. Check your internet connection and the error above.
pause
exit /b 1
