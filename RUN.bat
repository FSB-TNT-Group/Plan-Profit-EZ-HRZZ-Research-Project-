@echo off
rem Plan-Profit-EZ: double-click to start. First start prepares Python and the database.
setlocal
title Plan-Profit-EZ
cd /d "%~dp0app\backend"

rem ---- Find Python: the "py" launcher first (works even without "Add to PATH"), then "python"
set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    echo.
    echo Python was not found.
    echo Install Python 3.12 from https://www.python.org/downloads/
    echo On the first screen of the installer tick "Add python.exe to PATH".
    echo Then close this window and double-click RUN.bat again.
    echo.
    pause
    exit /b 1
)

rem ---- First start only: Python environment and packages
if not exist ".venv\Scripts\python.exe" (
    echo Preparing Python environment, first start only, about 1 minute...
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)
if not exist ".venv\packages_ok.txt" (
    echo Installing Python packages...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 goto failed
    echo ok> ".venv\packages_ok.txt"
    echo Packages installed.
)

rem ---- Database check (asks for settings on the first start), then the app
".venv\Scripts\python.exe" app.py --open-browser
echo.
echo Plan-Profit-EZ has stopped.
pause
exit /b 0

:failed
echo.
echo Preparation failed, see the message above.
echo Check the internet connection and start RUN.bat again.
pause
exit /b 1
