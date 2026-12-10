#!/usr/bin/env bash
# Builds a double-clickable macOS app bundle: dist/CPUSchedulerDesktop.app
set -euo pipefail
cd "$(dirname "$0")"

python3 -m PyInstaller --noconfirm --windowed --add-data "engine:engine" --name CPUSchedulerDesktop main.py
echo ""
echo "Done: dist/CPUSchedulerDesktop.app"
