@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto deps
py -3 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" (
  echo Install Python 3.11 or newer, then run install.bat again.
  popd
  exit /b 1
)
:deps
".venv\Scripts\python.exe" -m pip install -r requirements.txt
set "SQ1_EXIT=%ERRORLEVEL%"
popd
exit /b %SQ1_EXIT%
