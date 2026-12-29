@echo off
setlocal
cd /d "%~dp0"
title Lumen - local statistical reports

if not exist ".venv\Scripts\python.exe" (
  echo Lumen's Python environment was not found.
  echo Create it and install dependencies with:
  echo   py -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)

rem If Lumen is already running, just open the browser.
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1; if ($r.StatusCode -eq 200) { exit 0 } } catch { }; exit 1" >nul 2>nul
if not errorlevel 1 (
  echo Lumen is already running. Opening http://127.0.0.1:8000 ...
  start "" "http://127.0.0.1:8000"
  timeout /t 2 /nobreak >nul
  exit /b 0
)

echo Starting Lumen at http://127.0.0.1:8000 ...
start "Lumen server" /min ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000

rem Wait briefly for the local server, then open the browser.
for /l %%i in (1,1,40) do (
  powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1; if ($r.StatusCode -eq 200) { exit 0 } } catch { }; exit 1" >nul 2>nul
  if not errorlevel 1 goto :ready
  timeout /t 1 /nobreak >nul
)
echo The server did not start in time. Check that port 8000 is free and try again.
pause
exit /b 1

:ready
start "" "http://127.0.0.1:8000"
echo Lumen is running. Close the minimized "Lumen server" window to stop it.
timeout /t 4 /nobreak >nul
endlocal
