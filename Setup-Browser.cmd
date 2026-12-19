@echo off
setlocal
cd /d "%~dp0"
call scripts\Prepare.cmd
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-browser.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto failed
echo Browser setup complete. Choose Application kit and Review application only where permitted.
pause
exit /b 0
:failed
echo Browser setup did not finish. You can still use the dashboard.
pause
exit /b 1
