@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto alt
py -3 -m venv .venv
if not errorlevel 1 goto deps
:alt
python -m venv .venv
if errorlevel 1 goto noPython
:deps
".venv\Scripts\python.exe" -c "import sys;sys.exit(sys.version_info[:2] < (3,11))"
if errorlevel 1 goto noPython
if exist ".venv\jobpilot-ready-v1" goto check
:install
echo Installing the local Project packages in .venv ...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
echo ready> ".venv\jobpilot-ready-v1"
:check
".venv\Scripts\python.exe" -c "import jobpilot.app"
if errorlevel 1 (
  echo Check Python and packages. Recreate the .venv folder if you moved the project.
  exit /b 1
)
exit /b 0
:noPython
echo Install Python 3.11 or newer from python.org with the Python launcher. Python 3.12 is recommended.
exit /b 1
