@echo off
setlocal
rem The program lives in the Data folder next to this file.
cd /d "%~dp0Data"
title AFK Echo

rem Running straight from inside the zip puts us in a temp folder: ask to extract first.
echo "%~dp0" | find /i "\Temp\" >nul && (
  echo It looks like AFK Echo is still inside the zip file.
  echo.
  echo Please close this window, right-click AFK-Echo.zip, choose "Extract All...",
  echo then open the extracted AFK Echo folder and double-click "Start AFK Echo (Windows)".
  pause
  exit /b 1
)

rem Find Python 3 (the "py" launcher comes with the python.org installer).
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && python -c "import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python 3 is not installed. AFK Echo needs it to run.
  echo.
  choice /m "Install Python 3.12 now using winget"
  if errorlevel 2 (
    echo Get it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^), then run this again.
    pause
    exit /b 1
  )
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo Python is installed. Close this window and double-click "Start AFK Echo (Windows)" again.
  pause
  exit /b 0
)

rem Optional helper for unpacking .7z downloads; AFK Echo works without it if 7-Zip is installed.
%PY% -c "import py7zr, PIL" >nul 2>nul || (
  echo First run: installing helpers for unpacking downloads and showing box art...
  %PY% -m pip install --user --quiet py7zr pillow
)

rem Check that AFK Echo loads; if it can't, show why here instead of failing silently.
%PY% -c "import sys; sys.path.insert(0, '.'); import afkecho.gui" || (
  echo.
  echo AFK Echo could not start. The error is shown above.
  pause
  exit /b 1
)

rem Start AFK Echo without a console window, using the windowless Python next to the one found above.
set "PYW="
for /f "usebackq delims=" %%i in (`%PY% -c "import os, sys; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"`) do set "PYW=%%i"
if defined PYW if exist "%PYW%" (
  start "" "%PYW%" AFKEcho.pyw
  goto :done
)
%PY% AFKEcho.pyw
:done
endlocal
