@echo off
setlocal
cd /d "%~dp0"
call scripts\Prepare.cmd
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m jobpilot
if errorlevel 1 goto failed
exit /b 0
:failed
echo JobPilot could not start. See the message above and README.md.
pause
exit /b 1
