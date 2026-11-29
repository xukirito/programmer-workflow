#!/usr/bin/env python3
from __future__ import annotations

import http.client
import subprocess
import sys
import webbrowser
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8765
QUICK_URL = "http://127.0.0.1:8765/quick?host=kimi"


def server_ready() -> bool:
    connection = http.client.HTTPConnection(HOST, PORT, timeout=0.5)
    try:
        connection.request("GET", "/quick?host=kimi")
        response = connection.getresponse()
        response.read(0)
        location = response.getheader("Location") or ""
        return response.status == 302 and location.startswith("/?host=kimi#token=")
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def main() -> int:
    if server_ready():
        if webbrowser.open(QUICK_URL):
            return 0
        print("Open this URL manually: " + QUICK_URL, file=sys.stderr)
        return 2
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
        str(PORT),
        "--open",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
