@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "SQ1_PYTHONW=%CD%\.venv\Scripts\pythonw.exe"
if not exist "%SQ1_PYTHONW%" (
  echo Run install.bat first.
  popd
  exit /b 1
)
start "" "%SQ1_PYTHONW%" "%CD%\app.py" --obl
set "SQ1_EXIT=%ERRORLEVEL%"
popd
exit /b %SQ1_EXIT%
