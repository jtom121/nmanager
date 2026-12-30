@echo off
REM Double-click this file to start NManager. It just runs play.py using
REM whichever Python is on your system.
REM
REM If double-clicking does nothing, see PUBLISHING.txt -- you can also open
REM Command Prompt, navigate into this project folder, and type: python play.py

cd /d "%~dp0"

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python play.py
) else (
    where py >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        py play.py
    ) else (
        echo ============================================================
        echo Python was not found on this computer.
        echo Install it from https://www.python.org/downloads/
        echo IMPORTANT: during install, check the box that says
        echo "Add Python to PATH" before clicking Install.
        echo ============================================================
    )
)

echo.
pause
