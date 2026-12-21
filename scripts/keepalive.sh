#!/usr/bin/env bash
# Keeps WSL (and with it Docker and CareerPilot) running while the "Start CareerPilot" window is open.
# Windows shuts WSL down a few seconds after the last WSL program exits, which stops Docker Engine inside it.
# Closing the window ends this script; WSL then shuts down and the containers stop. Your data is kept.
echo
echo "CareerPilot is running at http://localhost:5173"
echo "Keep this window open while you use it. Close it (or run Stop CareerPilot.cmd) when you're done."
exec sleep infinity
