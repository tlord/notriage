#!/usr/bin/env bash
# Header Prefatory Block
# Base Name: run_notriage
# Version: 0.0.3 (aae)
# Functional Summary: Top-level entry point loader for Notriage. Verifies folder directory structure and launches n3_core/notriage.py.
# --- Python Executable Wrapper ---
""":"
exec python3 "$0" "$@"
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Ensure required subdirectories exist
REQUIRED_DIRS = [
    os.path.join(PROJECT_ROOT, "n3_core"),
    os.path.join(PROJECT_ROOT, "n3_helpers"),
    os.path.join(PROJECT_ROOT, "n3_assets", "splashin"),
    os.path.join(PROJECT_ROOT, "n3_assets", "splashout"),
    os.path.join(PROJECT_ROOT, "n3_misc")
]

for d in REQUIRED_DIRS:
    os.makedirs(d, exist_ok=True)

# Add project root and core to Python path for clean imports
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, "n3_core"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "n3_helpers"))

if __name__ == "__main__":
    try:
        from n3_core.notriage import main
        main()
    except Exception as e:
        print(f"[CRITICAL ERROR] Unable to start Notriage from loader: {e}")
        sys.exit(1)
