@echo off
setlocal
cd /d "%~dp0"
echo Close both JobPilot dashboards and stop any running imports first.
echo This copies your old local job tracker. The original stays in place.
call scripts\Prepare.cmd
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m jobpilot.migrate
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Nothing was removed from the original project. Check README.md.
pause
exit /b 1
