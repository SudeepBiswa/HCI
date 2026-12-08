@echo off
rem Starts Voice Navigator. On first run, creates a Python 3.13 virtual environment
rem in .venv and installs the requirements.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment with Python 3.13...
    py -3.13 -m venv .venv || goto :no_python
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :install_failed
)

".venv\Scripts\python.exe" app.py
exit /b %errorlevel%

:no_python
echo.
echo Python 3.13 was not found. Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" and "py launcher", then run this file again.
pause
exit /b 1

:install_failed
echo.
echo Installing the requirements failed. See README.md, section Troubleshooting.
pause
exit /b 1
