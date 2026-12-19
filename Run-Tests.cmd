@echo off
setlocal
cd /d "%~dp0"
call scripts\Prepare.cmd
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-test.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m unittest tests.test_core tests.test_queue tests.test_career tests.test_review tests.test_followups tests.test_automation -v
if errorlevel 1 goto failed
node -e "process.exit(Number(process.versions.node.split('.')[0]) < 20 ? 1 : 0)" >nul 2>nul
if not errorlevel 1 (
  node --test tests\views.test.cjs tests\forms.test.cjs
  if errorlevel 1 goto failed
) else (
  echo Skipping optional JavaScript tests. They require Node 20 or newer.
)
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m unittest tests.test_browser -v
if errorlevel 1 goto failed
echo Tests complete.
pause
exit /b 0
:failed
echo Checks did not finish successfully.
pause
exit /b 1
