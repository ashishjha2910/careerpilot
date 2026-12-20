@echo off
rem Double-click to stop CareerPilot. Your data is kept.
title CareerPilot
wsl.exe --cd "%~dp0." -- bash scripts/stop.sh
timeout /t 4 >nul
