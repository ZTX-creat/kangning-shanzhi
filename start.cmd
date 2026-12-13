@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if not exist "dist\index.html" (
  echo [1/2] Frontend build not found, building...
  call npm.cmd run build
  if errorlevel 1 (
    echo Frontend build failed. Please check Node.js and npm.
    pause
    exit /b 1
  )
)

if not exist "data" mkdir "data"
python -m backend.serve --port 8060
if errorlevel 1 (
  echo.
  echo Failed to start. Run: python -m pip install -r requirements.txt
  pause
)
endlocal
