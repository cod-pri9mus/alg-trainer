@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "SQ1_PYTHONW=%CD%\.venv\Scripts\pythonw.exe"
if not exist "%SQ1_PYTHONW%" (
  echo Run install.bat first.
  popd
  exit /b 1
)
set "SQ1_LAUNCH_FLAG="
if "%~1"=="--no-browser" set "SQ1_LAUNCH_FLAG=--no-browser"
start "" "%SQ1_PYTHONW%" "%CD%\app.py" %SQ1_LAUNCH_FLAG%
set "SQ1_EXIT=%ERRORLEVEL%"
popd
exit /b %SQ1_EXIT%
