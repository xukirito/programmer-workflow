#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kimi_settings_hook as hook

HOST = "127.0.0.1"
PORT = 8765
QUICK_URL = "http://127.0.0.1:8765/quick?host=kimi"


def server_ready() -> bool:
    return hook._server_ready(PORT)


def open_port(port: int) -> int:
    url = f"http://{HOST}:{port}/quick?host=kimi"
    if webbrowser.open(url):
        return 0
    print("Open this URL manually: " + url, file=sys.stderr)
    return 2


def main() -> int:
    if server_ready():
        return open_port(PORT)
    discovered = hook._discover_server()
    if discovered is not None:
        return open_port(discovered)
    root = Path(__file__).resolve().parent.parent
    companion = root / "skills" / "programmer-workflow" / "scripts" / "companion.py"
    if not companion.is_file():
        print("companion.py is missing. Reinstall the complete plugin package.", file=sys.stderr)
        return 1
    return subprocess.call([
        sys.executable,
        str(companion),
        "settings",
        "--host",
        "kimi",
        "--workspace",
        str(root),
        "--port",
        "0",
        "--open",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
