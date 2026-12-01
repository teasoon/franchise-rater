@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\build_windows.ps1"
if errorlevel 1 (
  echo.
  echo Build failed. See output above.
  pause
  exit /b 1
)
echo.
echo Build complete: dist\FranchiseRater\FranchiseRater.exe
pause
