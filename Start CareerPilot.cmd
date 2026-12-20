@echo off
rem Double-click to start CareerPilot (Windows + WSL). Your data is kept between runs.
title CareerPilot
where wsl >nul 2>&1 || (echo WSL is not installed. See README: Quick start. & pause & exit /b 1)
wsl.exe --cd "%~dp0." -- bash scripts/start.sh
if errorlevel 1 (
  echo.
  echo CareerPilot did not start. The message above says why.
  pause
  exit /b 1
)
start "" "http://localhost:5173"
timeout /t 4 >nul
