@echo off
setlocal
cd /d "%~dp0"
echo This creates a Windows scheduled task for 09:00 local time.
echo It runs your saved workflow, including any enabled Gmail checks and local exports.
choice /M "Enable daily preparation"
if errorlevel 2 exit /b 0
call scripts\Prepare.cmd
if errorlevel 1 goto fail
powershell.exe -NoProfile -File "%~dp0Schedule-Daily.ps1" -At "09:00"
if errorlevel 1 goto fail
echo Scheduled. Check Today after the next run.
pause
exit /b 0
:fail
echo Check Task Scheduler and the troubleshooting instructions in README.md.
pause
exit /b 1
