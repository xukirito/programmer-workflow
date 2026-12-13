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
        from lib.memory_nudge import additional_context as memory_context, inspect_memory_prompt

        workspace = Path(str(payload.get("cwd") or Path.cwd())).resolve()
        config = load_plugin_config(workspace)
        prompt = payload.get("prompt") or ""
        contexts = []
        if config.get("memoryNudgeEnabled", True):
            contexts.append(memory_context(inspect_memory_prompt(prompt)))
        if config.get("promptCoachEnabled", False):
            result = inspect_prompt(prompt, int(config["promptCoachCharThreshold"]))
            contexts.append(additional_context(result))
        context = "\n\n".join(item for item in contexts if item)
        if context:
            sys.stdout.write(context + "\n")
        return 0
    except Exception:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
