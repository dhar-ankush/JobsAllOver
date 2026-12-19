@echo off
setlocal
cd /d "%~dp0"
call scripts\Prepare.cmd
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m jobpilot prepare
if errorlevel 1 goto fail
echo Done. Open the Daily queue in JobPilot to review.
pause
exit /b 0
:fail
echo Some steps did not complete. Read the report above before trying again.
pause
exit /b 1
