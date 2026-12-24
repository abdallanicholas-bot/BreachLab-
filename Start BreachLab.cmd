@echo off
setlocal
cd /d "%~dp0"
if exist "BreachLab.exe" (
  "BreachLab.exe"
  goto done
)
echo BreachLab source setup requires Python 3.12 and Node.js 24 with npm.
echo For an installation without those tools, use the Windows standalone build.
where py >nul 2>nul
if errorlevel 1 (
  echo Install Python with the Python launcher or download the standalone package.
  pause
  exit /b 1
)
if not exist ".venv\breachlab-build.txt" (
  choice /M "Install dependencies in this project folder and start BreachLab"
  if errorlevel 2 exit /b 0
)
py -3.12 launch.py
:done
if errorlevel 1 pause
