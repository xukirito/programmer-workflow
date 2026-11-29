#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
COMPANION="$ROOT/skills/programmer-workflow/scripts/companion.py"
LAUNCHER="$ROOT/scripts/kimi_open_settings.py"

if [ ! -f "$COMPANION" ]; then
  echo "companion.py was not next to this launcher. Reinstall the complete plugin package." >&2
  exit 1
fi
if [ ! -f "$LAUNCHER" ]; then
  echo "kimi_open_settings.py is missing. Reinstall the complete plugin package." >&2
  exit 1
fi

if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1 && python --version >/dev/null 2>&1; then
  PYTHON=python
else
  echo "Python 3.8+ was not found. Install Python and try again." >&2
  exit 1
fi

exec "$PYTHON" "$LAUNCHER"
