@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m capitalbridge %*
) else (
  py -3.12 -m capitalbridge %*
)
exit /b %errorlevel%
