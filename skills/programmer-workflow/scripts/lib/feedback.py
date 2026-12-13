"""Opt-in structured feedback without prompts, command arguments or full paths."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .common import atomic_write_json, ensure_dir, load_plugin_config, locked, new_id, now_iso, workspace_state

PATHS = ("direct", "single_delegate", "run")
VERDICTS = ("", "pass", "needs_changes", "blocked")


def _text(value: Any, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _count(value: Any) -> int:
    try:
        return max(0, min(1000000, int(value)))
    except (TypeError, ValueError):
        return 0


def _token(value: Any) -> int | None:
    if value is None or value == "unknown":
        return None
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return None


def normalize_feedback(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise ValueError("feedback must be an object")
    path = _text(spec.get("execution_path"), 30)
    if path not in PATHS:
        raise ValueError("execution_path must be direct, single_delegate or run")
    verdict = _text(spec.get("review_verdict"), 30).lower()
    if verdict not in VERDICTS:
        raise ValueError("invalid review verdict")
    coach = spec.get("prompt_coach") if isinstance(spec.get("prompt_coach"), dict) else {}
    usage = spec.get("usage") if isinstance(spec.get("usage"), dict) else {}
    return {
        "execution_path": path,
        "requested_model": _text(spec.get("requested_model")),
        "effective_model": _text(spec.get("effective_model")),
        "route_source": _text(spec.get("route_source"), 50),
        "fallback_reason": _text(spec.get("fallback_reason"), 80),
        "ticket_count": _count(spec.get("ticket_count")),
        "checks_passed": _count(spec.get("checks_passed")),
        "checks_failed": _count(spec.get("checks_failed")),
        "rework_count": _count(spec.get("rework_count")),
        "review_verdict": verdict,
        "prompt_coach": {
            "triggered": bool(coach.get("triggered", False)),
            "blocking": bool(coach.get("blocking", False)),
            "kind": _text(coach.get("kind"), 40),
            "continued": bool(coach.get("continued", False)),
        },
        "usage": {
            "input_tokens": _token(usage.get("input_tokens")),
            "output_tokens": _token(usage.get("output_tokens")),
        },
    }


def record_feedback(workspace: Path, spec: Any) -> dict[str, Any]:
    if not load_plugin_config(workspace).get("feedbackEnabled", False):
        return {"recorded": False, "reason": "disabled"}
    entry = normalize_feedback(spec)
    entry["feedback_id"] = new_id("f")
    entry["created_at"] = now_iso()
    root = ensure_dir(workspace_state(workspace) / "feedback")
    with locked(root / ".lock"):
        with (root / "events.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {"recorded": True, "feedback_id": entry["feedback_id"]}


def _events(workspace: Path) -> list[dict[str, Any]]:
    path = workspace_state(workspace) / "feedback" / "events.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    result = []
    for line in lines[-10000:]:
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            result.append(value)
    return result


def summarize_feedback(workspace: Path) -> dict[str, Any]:
    events = _events(workspace)
    paths = Counter(item.get("execution_path") for item in events)
    verdicts = Counter(item.get("review_verdict") for item in events if item.get("review_verdict"))
    fallbacks = Counter(item.get("fallback_reason") for item in events if item.get("fallback_reason"))
    input_tokens = [_token((item.get("usage") or {}).get("input_tokens")) for item in events]
    output_tokens = [_token((item.get("usage") or {}).get("output_tokens")) for item in events]
    return {
        "schema": 1,
        "events": len(events),
        "execution_paths": dict(paths),
        "review_verdicts": dict(verdicts),
        "fallbacks": dict(fallbacks),
        "checks_passed": sum(_count(item.get("checks_passed")) for item in events),
        "checks_failed": sum(_count(item.get("checks_failed")) for item in events),
        "rework_count": sum(_count(item.get("rework_count")) for item in events),
        "prompt_coach": {
            "triggered": sum(bool((item.get("prompt_coach") or {}).get("triggered")) for item in events),
            "blocking": sum(bool((item.get("prompt_coach") or {}).get("blocking")) for item in events),
            "continued": sum(bool((item.get("prompt_coach") or {}).get("continued")) for item in events),
        },
        "usage": {
            "input_tokens": sum(value for value in input_tokens if value is not None) if events and all(value is not None for value in input_tokens) else "unknown",
            "output_tokens": sum(value for value in output_tokens if value is not None) if events and all(value is not None for value in output_tokens) else "unknown",
        },
        "privacy": "structured counters only; no prompts, command arguments or full paths",
    }


def export_feedback(workspace: Path, output: Path | None = None) -> dict[str, Any]:
    summary = summarize_feedback(workspace)
    target = output or (workspace_state(workspace) / "feedback" / "summary.json")
    atomic_write_json(target, summary)
    return {"summary": summary, "file": str(target)}
