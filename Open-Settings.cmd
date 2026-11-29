@echo off
setlocal
set "ROOT=%~dp0"
set "COMPANION=%ROOT%skills\programmer-workflow\scripts\companion.py"
set "LAUNCHER=%ROOT%scripts\kimi_open_settings.py"

if not exist "%COMPANION%" (
  echo companion.py was not next to this launcher. Reinstall the complete plugin package.
  pause
  exit /b 1
)
if not exist "%LAUNCHER%" (
  echo kimi_open_settings.py is missing. Reinstall the complete plugin package.
  pause
  exit /b 1
)

set "PYTHON="
where py >nul 2>&1
if not errorlevel 1 (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PYTHON=py -3"
)
if not defined PYTHON (
  where python >nul 2>&1
  if not errorlevel 1 (
    python --version >nul 2>&1
    if not errorlevel 1 set "PYTHON=python"
  )
)
if not defined PYTHON (
  where python3 >nul 2>&1
  if not errorlevel 1 (
    python3 --version >nul 2>&1
    if not errorlevel 1 set "PYTHON=python3"
  )
)
if not defined PYTHON (
  echo Python 3.8+ was not found. Install Python or the Python Launcher and try again.
  pause
  exit /b 1
)

%PYTHON% "%LAUNCHER%"
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
  echo.
  echo The settings launcher failed with exit code %EXIT_CODE%.
  pause
)
exit /b %EXIT_CODE%
