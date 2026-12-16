@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import PySide6.QtWidgets,cv2,scipy,skimage,shapely,PIL,numpy" >nul 2>&1
if not errorlevel 1 goto run
:setup
if not exist ".venv\Scripts\python.exe" (
  python -c "import sys,struct;sys.exit(sys.version_info[:2]!=(3,13) or struct.calcsize('P')!=8)" >nul 2>&1
  if errorlevel 1 (
    py -3.13 -m venv .venv || goto failure
  ) else (
    python -m venv .venv || goto failure
  )
)
if exist "output\offline\wheels" (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links "output\offline\wheels" -r "python\requirements-win313.txt" || goto failure
) else (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r "python\requirements-win313.txt" || goto failure
)
:run
set "PYTHONPATH=%CD%\python"
".venv\Scripts\python.exe" -m htrbench %*
if errorlevel 1 goto failure
exit /b 0
:failure
echo See docs\Python_guide_ja.md for setup. Use Python 3.13 x64 on Windows.
if "%~1"=="" pause
exit /b 1
