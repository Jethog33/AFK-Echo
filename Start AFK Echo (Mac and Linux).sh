#!/bin/sh
# Start AFK Echo on macOS or Linux:  sh "Start AFK Echo (Mac and Linux).sh"
cd "$(dirname "$0")/Data"
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then
  echo "Python 3 is required. Install it from https://www.python.org/downloads/ or your package manager."
  exit 1
fi
if ! "$PY" -c "import tkinter" 2>/dev/null; then
  echo "Python's Tk support is missing. On Debian/Ubuntu: sudo apt install python3-tk"
  echo "On Fedora: sudo dnf install python3-tkinter. On macOS use the python.org installer."
  exit 1
fi
"$PY" -c "import py7zr, PIL" 2>/dev/null || "$PY" -m pip install --user --quiet py7zr pillow 2>/dev/null
exec "$PY" AFKEcho.pyw
