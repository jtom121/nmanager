#!/bin/bash
# Double-click this file (on Mac, you may need to right-click and choose
# "Open" the first time, since it's not from the App Store) to start
# NManager. It just runs play.py using whichever python3 is on your system.
#
# If double-clicking does nothing or shows a text editor instead of running
# it, see PUBLISHING.txt -- you can also just open Terminal, drag this project
# folder in, and type: python3 play.py

cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
    python3 play.py
elif command -v python >/dev/null 2>&1; then
    python play.py
else
    echo "============================================================"
    echo "Python was not found on this computer."
    echo "Install it from https://www.python.org/downloads/ and try again."
    echo "============================================================"
fi

echo
read -p "Press Enter to close this window..."
