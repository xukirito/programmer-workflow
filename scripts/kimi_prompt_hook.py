#!/usr/bin/env python3
"""Kimi UserPromptSubmit hook for opt-in deterministic prompt coaching."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def main() -> int:
    try:
        from lib.common import configure_stdio

        configure_stdio()
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            return 0
        os.environ["PROGRAMMER_WORKFLOW_HOST"] = "kimi"
        from lib.common import load_plugin_config
        from lib.prompt_coach import additional_context, inspect_prompt

        workspace = Path(str(payload.get("cwd") or Path.cwd())).resolve()
        config = load_plugin_config(workspace)
        if not config.get("promptCoachEnabled", False):
            return 0
        result = inspect_prompt(payload.get("prompt") or "", int(config["promptCoachCharThreshold"]))
        context = additional_context(result)
        if context:
            sys.stdout.write(context + "\n")
        return 0
    except Exception:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
