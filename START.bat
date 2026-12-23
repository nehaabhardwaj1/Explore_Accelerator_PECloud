@echo off
title Explore Accelerator — SAP S/4HANA Cloud PE (Python/FastAPI)
echo.
echo  ███████╗██╗   ██╗██╗      ██████╗██████╗ ██╗   ██╗███╗   ███╗
echo  ██╔════╝██║   ██║██║     ██╔════╝██╔══██╗██║   ██║████╗ ████║
echo  █████╗  ██║   ██║██║     ██║     ██████╔╝██║   ██║██╔████╔██║
echo  ██╔══╝  ██║   ██║██║     ██║     ██╔══██╗██║   ██║██║╚██╔╝██║
echo  ██║     ╚██████╔╝███████╗╚██████╗██║  ██║╚██████╔╝██║ ╚═╝ ██║
echo  ╚═╝      ╚═════╝ ╚══════╝ ╚═════╝╚═╝  ╚═╝ ╚═════╝ ╚═╝     ╚═╝
echo.
echo  SAP S/4HANA Cloud Public Edition — KDD Generator (Python/FastAPI)
echo  ================================================================
echo.

:: Find Python. Prefer the py launcher: a bare "python" usually resolves to the
:: Microsoft Store alias stub, which fails instead of running Python.
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if defined PY goto :pyfound
python --version >nul 2>&1 && set "PY=python"
if defined PY goto :pyfound

echo ERROR: Python not found. Install Python 3.10+ from python.org
echo        During install, tick "Add Python to PATH".
pause
exit /b 1

:pyfound
if not exist ".venv\" (
    echo Creating virtual environment...
    %PY% -m venv .venv
)

call .venv\Scripts\activate.bat

if not exist ".deps_installed" (
    echo Installing Python dependencies...
    pip install -r requirements.txt -q
    echo. > .deps_installed
)

:: Start server
echo.
echo  Starting server on http://localhost:3000
echo  Press Ctrl+C to stop.
echo.
python server.py

pause
