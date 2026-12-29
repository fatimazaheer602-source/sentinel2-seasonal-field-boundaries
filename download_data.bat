@echo off
rem Windows: downloads the dataset. Arguments are passed to download_data.py.
if exist "%~dp0.venv\Scripts\python.exe" goto venv
where py >nul 2>nul
if not errorlevel 1 goto launcher
python -I -B "%~dp0download_data.py" %*
exit /b %errorlevel%
:venv
"%~dp0.venv\Scripts\python.exe" -I -B "%~dp0download_data.py" %*
exit /b %errorlevel%
:launcher
py -3 -I -B "%~dp0download_data.py" %*
exit /b %errorlevel%
