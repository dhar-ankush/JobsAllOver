@echo off
setlocal
cd /d "%~dp0"
echo JobPilot AI 1.6 - local setup
echo Use this once after extracting the ZIP. Close older JobPilot windows first.
call scripts\Prepare.cmd
if errorlevel 1 goto problem
if defined JOBPILOT_HOME goto custom
if exist "private\live.sqlite3" goto ready
choice /M "Copy your tracker from an earlier JobPilot folder before starting"
if errorlevel 3 goto problem
if errorlevel 2 goto ready
if not errorlevel 1 goto problem
".venv\Scripts\python.exe" -m jobpilot.migrate
if errorlevel 1 goto problem
goto ready
:custom
echo JOBPILOT_HOME is set. Your chosen data directory takes priority.
echo To migrate a tracker to an empty custom directory, run Upgrade-JobPilot.cmd first.
choice /M "Continue using your custom directory"
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 0
:ready
if not defined JOBPILOT_HOME if not exist "private\inbox" mkdir "private\inbox"
echo The daily task runs at 09:00 local time when signed in.
echo It reads saved sources and local inbox files, ranks jobs, prepares drafts
echo and refreshes reminders. Gmail needs separate setup and saved permission.
echo This does not send applications or email. Existing tasks stay in place.
choice /M "Register the daily JobPilot task on this PC"
if errorlevel 2 goto dashboard
if not errorlevel 1 goto dashboard
powershell.exe -NoProfile -File "%~dp0Schedule-Daily.ps1" -At "09:00"
if not errorlevel 1 goto dashboard
echo Automatic registration did not complete. Check for an existing task.
echo You can still use Run full workflow in Today. See README.md for scheduling.
pause
:dashboard
".venv\Scripts\python.exe" -m jobpilot
if errorlevel 1 goto problem
exit /b 0
:problem
echo Setup stopped. Check the message above. Your original tracker is unchanged.
pause
exit /b 1
