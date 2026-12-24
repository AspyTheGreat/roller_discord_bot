@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Preparing a separate Python environment for the trial...
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto failed
echo Starting the presence trial. Press Ctrl+C to stop. Leave Vercel running.
".venv\Scripts\python.exe" worker.py --trial
if errorlevel 1 goto failed
exit /b 0

:failed
echo The trial stopped. Check the error above. Python 3.12 or 3.14 is recommended.
pause
exit /b 1
