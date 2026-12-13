@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "framework=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\selected-framework"
set "runtime="
if exist "%framework%" set /p runtime=<"%framework%"
set "interpreter=python"
if exist "%runtime%\dependencies\python\python.exe" set "interpreter=%runtime%\dependencies\python\python.exe"
if exist ".venv\Scripts\python.exe" set "interpreter=.venv\Scripts\python.exe"
"%interpreter%" -m rq11.study || exit /b 1
"%interpreter%" -m unittest discover -s tests -v || exit /b 1
