#!/usr/bin/env python3
"""Start or discover the correct loopback settings server for Kimi."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

PORT = 8765
HOST = "127.0.0.1"
API_VERSION = 2


def _expected_root() -> Path:
    override = os.environ.get("PROGRAMMER_WORKFLOW_GLOBAL")
    if override:
        return Path(os.path.abspath(os.path.expanduser(override)))
    home = os.environ.get("KIMI_HOME") or "~/.kimi-code"
    return Path(os.path.abspath(os.path.expanduser(home))) / "programmer-workflow"


def _root_hash() -> str:
    logical = os.path.normcase(os.path.abspath(str(_expected_root())))
    return hashlib.sha256(logical.encode("utf-8")).hexdigest()


def _schema_fingerprint() -> str:
    companion = _companion()
    if companion is None:
        return ""
    scripts = str(companion.parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    try:
        from lib.config import config_schema_fingerprint
        return config_schema_fingerprint()
    except (ImportError, OSError, ValueError):
        return ""


def _health(port: int) -> Optional[Dict[str, Any]]:
    connection = http.client.HTTPConnection(HOST, port, timeout=0.5)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        raw = response.read()
        if response.status != 200:
            return None
        payload = json.loads(raw.decode("utf-8"))
        expected = {
            "ok": True,
            "application": "programmer-workflow",
            "apiVersion": API_VERSION,
            "host": "kimi",
            "configRootHash": _root_hash(),
            "configSchema": _schema_fingerprint(),
        }
        if all(payload.get(key) == value for key, value in expected.items()):
            return payload
        return None
    except (OSError, ValueError, UnicodeError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def _server_ready(port: int) -> bool:
    return _health(port) is not None


def _discover_server() -> Optional[int]:
    path = _expected_root() / "settings-server.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        port = int(payload["port"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return port if _server_ready(port) else None


def _companion() -> Optional[Path]:
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent / "skills" / "programmer-workflow" / "scripts" / "companion.py",
        here.parent / "companion.py",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _workspace(payload: Dict[str, Any]) -> Path:
    candidate = payload.get("cwd")
    if candidate:
        path = Path(str(candidate)).expanduser()
        if path.is_dir():
            return path.resolve()
    for name in ("KIMI_PROJECT_DIR", "KIMI_WORKSPACE"):
        candidate = os.environ.get(name)
        if candidate and Path(candidate).is_dir():
            return Path(candidate).resolve()
    return Path.cwd().resolve()


def _read_payload() -> Dict[str, Any]:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError, UnicodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _spawn(companion: Path, workspace: Path, port: int) -> None:
    command = [
        sys.executable, str(companion), "settings", "--host", "kimi",
        "--workspace", str(workspace), "--port", str(port),
    ]
    kwargs = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "cwd": str(workspace),
        "close_fds": True,
    }
    if os.name == "nt":
        flags = 0
        flags |= getattr(subprocess, "DETACHED_PROCESS", 0)
        flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(command, **kwargs)


def main() -> int:
    payload = _read_payload()
    if _server_ready(PORT):
        return 0
    companion = _companion()
    if companion is None:
        return 0
    workspace = _workspace(payload)
    try:
        _spawn(companion, workspace, PORT)
    except OSError:
        return 0
    for _ in range(20):
        if _server_ready(PORT):
            return 0
        time.sleep(0.1)

    # A stale or unrelated fixed-port server is never reused or killed.
    try:
        _spawn(companion, workspace, 0)
    except OSError:
        return 0
    for _ in range(30):
        port = _discover_server()
        if port is not None:
            print(f"Programmer Workflow settings: http://{HOST}:{port}/quick?host=kimi", file=sys.stderr)
            return 0
        time.sleep(0.1)
    print("Programmer Workflow settings server did not become ready; use the settings command on a random port.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
