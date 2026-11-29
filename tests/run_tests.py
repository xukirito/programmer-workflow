#!/usr/bin/env python3
"""Run the Programmer Workflow test suite with the standard library only."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

SKIP_VALUES = {"1", "true", "yes", "on", "none", "off", "0", "false", "no"}


def node_version(node: str) -> tuple[int, int] | None:
    """Best-effort major/minor probe; never fail the suite on this."""
    try:
        proc = subprocess.run(
            [node, "-p", "process.versions.node"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if proc.returncode != 0:
        return None
    parts = proc.stdout.strip().split(".")
    try:
        return int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
    except (IndexError, ValueError):
        return None


def node_engines() -> str:
    try:
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    engines = package.get("engines") if isinstance(package, dict) else None
    return str(engines.get("node") or "") if isinstance(engines, dict) else ""


def main() -> int:
    requested = os.environ.get("WC_NODE", "").strip()
    skip_node = os.environ.get("WC_SKIP_NODE", "").strip().lower() in SKIP_VALUES
    if requested.lower() in SKIP_VALUES:
        # WC_NODE=none is the documented explicit opt-out.
        skip_node = True
    if skip_node:
        os.environ.pop("WC_NODE", None)
        print("[tests] Node checks explicitly skipped (WC_SKIP_NODE / WC_NODE=none).", file=sys.stderr)
    else:
        if not requested:
            node = shutil.which("node")
            if node:
                os.environ["WC_NODE"] = node
            else:
                print(
                    "[tests] Node is not on PATH; Node checks will skip. "
                    "Set WC_NODE, or WC_SKIP_NODE=1 to make this explicit.",
                    file=sys.stderr,
                )
        node = os.environ.get("WC_NODE")
        if node:
            version = node_version(node)
            engines = node_engines()
            if version is not None and (version[0] < 22 or (version[0] == 22 and version[1] < 19)):
                print(
                    f"[tests] WARNING: Node {version[0]}.{version[1]} is below the "
                    f"package.json engines requirement ({engines or 'unknown'}). "
                    "JS checks still run, but this is not the supported host runtime.",
                    file=sys.stderr,
                )
    suite = unittest.defaultTestLoader.discover(str(HERE), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
