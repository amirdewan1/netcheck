@echo off
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -m netcheck
) else (
    python -m netcheck
)
if errorlevel 1 pause
