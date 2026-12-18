#!/usr/bin/env python3
"""No-op: product UX is integrated into ui/main_window.py on main.

Older versions of this script could corrupt main_window.py (IndentationError).
If the app fails to start, restore from git:

    git checkout origin/main -- ui/main_window.py main.py Quillora.spec
    git pull origin main
"""
print("Already integrated into main — nothing to do.")
