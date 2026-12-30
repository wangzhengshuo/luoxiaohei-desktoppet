@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
    echo.
    echo Installation failed. Read the message above, then retry.
    pause
    exit /b 1
)
echo.
echo Installation complete. You can now close this window and start the pet.
pause
