"""Evidence-bound, incrementally maintained project handoff summaries."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Iterable

from .common import (
    atomic_write_json,
    atomic_write_text,
    ensure_dir,
    now_iso,
    read_json,
    workspace_state,
)
from .orchestration import file_hash

TOPIC_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
KINDS = {"architecture", "features", "integration", "handoff"}
SECRET = re.compile(r"(?:sk-[A-Za-z0-9]{16,}|Bearer\s+[A-Za-z0-9._-]{16,}|(?:api[_-]?key|password|secret|token)\s*[:=]\s*[^\s<>]{8,})", re.I)


class ContextError(ValueError):
    pass


def context_root(workspace: Path) -> Path:
    return workspace_state(workspace) / "context"


def _workspace_path(workspace: Path, value: Any) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise ContextError(f"evidence path must be workspace-relative: {value!r}")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        raise ContextError(f"invalid evidence path: {value!r}")
    resolved = (workspace / Path(*parts)).resolve()
    try:
        resolved.relative_to(workspace.resolve())
    except ValueError as exc:
        raise ContextError(f"evidence path escapes workspace: {value!r}") from exc
    return "/".join(parts)


def _load(workspace: Path) -> dict[str, Any]:
    data = read_json(context_root(workspace) / "manifest.json")
    if data is None:
        return {"schema": 1, "topics": []}
    if not isinstance(data, dict) or not isinstance(data.get("topics"), list):
        raise ContextError("project context manifest is invalid; refusing to overwrite it")
    return data


def _save(workspace: Path, data: dict[str, Any]) -> None:
    data["updated_at"] = now_iso()
    root = context_root(workspace)
    ensure_dir(root)
    atomic_write_json(root / "manifest.json", data)
    lines = [
        "# PROJECT CONTEXT INDEX",
        "",
        "Rules and preferences stay in memory. Read only topics relevant to the current task; verify stale topics against source before relying on them.",
        "",
    ]
    for topic in data["topics"]:
        lines.append(
            f"- [{topic['kind']}] {topic['title']} — {topic['summary']} "
            f"(`{topic['path']}`; confidence={topic['confidence']}; evidence={', '.join(topic['evidence'][:4])})"
        )
    if not data["topics"]:
        lines.append("- No project topics recorded yet.")
    atomic_write_text(root / "INDEX.md", "\n".join(lines) + "\n")


def initialize(workspace: Path) -> dict[str, Any]:
    root = context_root(workspace)
    if not (root / "manifest.json").exists():
        _save(workspace, _load(workspace))
    return check(workspace)


def upsert(workspace: Path, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    if not isinstance(spec, dict):
        raise ContextError("topic spec must be an object")
    topic_id = str(spec.get("id") or "").strip().lower()
    kind = str(spec.get("kind") or "").strip().lower()
    title = str(spec.get("title") or "").strip()
    summary = re.sub(r"\s+", " ", str(spec.get("summary") or "")).strip()
    body = str(spec.get("body") or "").strip()
    confidence = str(spec.get("confidence") or "medium").strip().lower()
    if not TOPIC_ID.match(topic_id) or kind not in KINDS or not title or not summary:
        raise ContextError("topic needs valid id, kind, title and summary")
    if confidence not in ("high", "medium", "low"):
        raise ContextError("confidence must be high, medium or low")
    evidence_values = spec.get("evidence")
    if not isinstance(evidence_values, list) or not evidence_values:
        raise ContextError("topic needs at least one evidence file")
    evidence = [_workspace_path(workspace, value) for value in evidence_values[:40]]
    if SECRET.search(summary) or SECRET.search(body):
        raise ContextError("topic appears to contain a secret; redact it before saving")
    if len(summary) > 1000 or len(body) > 30000:
        raise ContextError("topic exceeds summary/body limits")
    relative = f"{topic_id}.md" if kind != "integration" else f"integrations/{topic_id}.md"
    target = context_root(workspace) / Path(*relative.split("/"))
    document = f"# {title}\n\n{summary}\n\n{body}\n\n## Evidence\n" + "".join(f"\n- `{path}`" for path in evidence) + "\n"
    hashes = {}
    evidence_meta = {}
    warnings = []
    for path in evidence:
        source = workspace / Path(*path.split("/"))
        if not source.is_file():
            raise ContextError(f"evidence file does not exist: {path}")
        stat = source.stat()
        hashes[path] = file_hash(source)
        evidence_meta[path] = {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": hashes[path]}
        if stat.st_size > 5_000_000:
            warnings.append(f"large evidence file: {path} ({stat.st_size} bytes)")
    data = _load(workspace)
    topic = {
        "id": topic_id,
        "kind": kind,
        "title": title[:300],
        "summary": summary,
        "path": relative.replace("\\", "/"),
        "evidence": evidence,
        "hashes": hashes,
        "evidence_meta": evidence_meta,
        "warnings": warnings,
        "keywords": [str(value).strip()[:100] for value in (spec.get("keywords") or [])[:20] if str(value).strip()],
        "confidence": confidence,
        "updated_at": now_iso(),
    }
    for index, existing in enumerate(data["topics"]):
        if existing.get("id") == topic_id:
            data["topics"][index] = topic
            break
    else:
        data["topics"].append(topic)
    ensure_dir(target.parent)
    atomic_write_text(target, document)
    _save(workspace, data)
    return topic


def check(workspace: Path, full: bool = False) -> dict[str, Any]:
    data = _load(workspace)
    stale = []
    hashed = 0
    metadata_hits = 0
    for topic in data["topics"]:
        changed = []
        missing = []
        for path in topic.get("evidence") or []:
            source = workspace / Path(*path.split("/"))
            if not source.is_file():
                changed.append(path)
                missing.append(path)
                continue
            expected = (topic.get("hashes") or {}).get(path)
            meta = (topic.get("evidence_meta") or {}).get(path) or {}
            stat = source.stat()
            if not full and meta and meta.get("size") == stat.st_size and meta.get("mtime_ns") == stat.st_mtime_ns:
                current = meta.get("sha256") or expected
                metadata_hits += 1
            else:
                current = file_hash(source)
                hashed += 1
            if current != expected:
                changed.append(path)
        if changed:
            stale.append({
                "id": topic.get("id"), "path": topic.get("path"),
                "changed_evidence": changed, "missing_evidence": missing,
            })
    return {
        "initialized": (context_root(workspace) / "manifest.json").exists(),
        "topics": len(data["topics"]),
        "stale": stale,
        "metadata_hits": metadata_hits,
        "hashed_files": hashed,
        "full": full,
        "index": str(context_root(workspace) / "INDEX.md"),
    }


def affected(workspace: Path, changed_files: Iterable[str]) -> dict[str, Any]:
    changed = {_workspace_path(workspace, value) for value in changed_files}
    data = _load(workspace)
    topics = [topic for topic in data["topics"] if changed.intersection(topic.get("evidence") or [])]
    return {"changed_files": sorted(changed), "affected": topics, "unchanged_count": len(data["topics"]) - len(topics)}


def boot(workspace: Path, budget: int) -> dict[str, Any]:
    root = context_root(workspace)
    if not (root / "manifest.json").exists():
        return {"initialized": False, "text": "", "stale_count": 0, "omitted": False}
    state = check(workspace)
    text = (root / "INDEX.md").read_text(encoding="utf-8")
    omitted = len(text) > budget
    if omitted:
        text = text[:budget].rsplit("\n", 1)[0] + "\n- [truncated] Read context/INDEX.md and relevant topics on demand."
    if state["stale"]:
        text += "\nSTALE TOPICS: " + ", ".join(item["id"] for item in state["stale"][:12])
    return {
        "initialized": True,
        "text": text,
        "stale_count": len(state["stale"]),
        "omitted": omitted,
    }
