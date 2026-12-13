"""Deterministic memory-protocol nudges; never stores or scans conversation history."""
from __future__ import annotations

from typing import Any

EXPLICIT = ("记住", "以后都", "今后都", "这个项目都", "remember this", "from now on")
CORRECTION = ("我说过", "上次也", "你又不", "不要再", "以后别", "一直都要", "每次都", "i said", "again you")


def inspect_memory_prompt(text: Any) -> dict[str, Any]:
    prompt = str(text or "")
    lowered = prompt.lower()
    if not prompt.strip() or prompt.lstrip().startswith("/"):
        kind = "none"
    elif any(token in lowered for token in EXPLICIT):
        kind = "explicit_remember"
    elif any(token in lowered for token in CORRECTION):
        kind = "persistent_correction"
    else:
        kind = "none"
    return {"triggered": kind != "none", "kind": kind, "prompt_stored": False}


def additional_context(result: dict[str, Any]) -> str:
    kind = result.get("kind")
    if kind == "explicit_remember":
        return (
            "PROGRAMMER WORKFLOW · MEMORY NUDGE\n"
            "The user's wording may be an explicit request to remember. Follow the memory protocol in this turn: "
            "determine user vs workspace scope, ask when scope is unclear, write active only for the explicit instruction, "
            "and report id/location/removal. Never store secrets or the raw prompt."
        )
    if kind == "persistent_correction":
        return (
            "PROGRAMMER WORKFLOW · MEMORY NUDGE\n"
            "The user may be repeating a durable correction. Continue and finish the current task first. At task close, "
            "consider one concise proposed memory candidate only if it has future value and evidence; ask for review, "
            "never auto-activate it, and do not store the raw prompt or scan prior transcripts."
        )
    return ""
