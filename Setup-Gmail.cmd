@echo off
setlocal
cd /d "%~dp0"
call scripts\Prepare.cmd
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-gmail.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m jobpilot gmail
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Gmail setup did not complete. For local imports use a saved .eml file.
pause
exit /b 1
