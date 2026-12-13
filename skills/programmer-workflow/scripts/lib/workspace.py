"""CMake-style source/runtime separation and conservative workspace tidy operations."""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .common import (
    atomic_write_json,
    ensure_dir,
    load_plugin_config,
    new_id,
    now_iso,
    read_json,
    workspace_state,
)

MAX_AUDIT_FILES = 5000


def _inside(workspace: Path, path: Path) -> Path:
    workspace = workspace.resolve()
    candidate = path.resolve()
    try:
        candidate.relative_to(workspace)
    except ValueError as exc:
        raise ValueError(f"path escapes workspace: {path}") from exc
    return candidate


def _rel(workspace: Path, path: Path) -> str:
    return path.resolve().relative_to(workspace.resolve()).as_posix()


def _tree_hash(path: Path) -> str:
    digest = hashlib.sha256()
    if path.is_file():
        digest.update(path.name.encode("utf-8"))
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    files = sorted(item for item in path.rglob("*") if item.is_file())
    for item in files[:MAX_AUDIT_FILES]:
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        with item.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def _size(path: Path) -> tuple[int, int]:
    if path.is_file():
        return path.stat().st_size, 1
    size = 0
    count = 0
    for item in path.rglob("*"):
        if item.is_file():
            size += item.stat().st_size
            count += 1
            if count >= MAX_AUDIT_FILES:
                break
    return size, count


def _read_prefix(path: Path, limit: int = 262144) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return ""


def _known_plan(path: Path) -> bool:
    text = _read_prefix(path)
    return "pwf-plan-checks-v1" in text or "这只是执行计划，不会自动执行" in text


def _known_prototype(path: Path) -> bool:
    text = _read_prefix(path)
    return 'id="wc-data"' in text and '"kind":"prototype"' in text.replace(" ", "")


def _known_logs(path: Path) -> bool:
    if not path.is_dir() or path.is_symlink():
        return False
    run_count = 0
    allowed_run_files = {"meta.json", "combined.log", "TRIAGE.md", "TRIAGE.json"}
    try:
        entries = list(path.iterdir())
    except OSError:
        return False
    for entry in entries:
        if entry.is_symlink():
            return False
        if entry.is_file():
            if entry.name != ".gitignore":
                return False
            continue
        if not entry.is_dir():
            return False
        meta = read_json(entry / "meta.json", {})
        if not isinstance(meta, dict) or not meta.get("command") or not meta.get("started_at") or not (entry / "combined.log").is_file():
            return False
        try:
            run_entries = list(entry.iterdir())
        except OSError:
            return False
        if any(item.is_symlink() or not item.is_file() or item.name not in allowed_run_files for item in run_entries):
            return False
        run_count += 1
    return run_count > 0


def _candidate(workspace: Path, source: Path, target: Path, kind: str, recognized: bool) -> dict[str, Any] | None:
    if not source.exists() or source.resolve() == target.resolve():
        return None
    size, files = _size(source)
    status = "ready" if recognized and not target.exists() else ("target_exists" if target.exists() else "unrecognized")
    return {
        "kind": kind,
        "source": _rel(workspace, source),
        "target": _rel(workspace, target),
        "status": status,
        "bytes": size,
        "files": files,
    }


def _layout() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "workspace-layout.json"
    return json.loads(path.read_text(encoding="utf-8"))


def audit_workspace(workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve()
    state = workspace_state(workspace)
    config = load_plugin_config(workspace)
    candidates = []
    for name in ("plan.md", "plan.html"):
        source = workspace / name
        candidate = _candidate(workspace, source, state / "plans" / name, "plan", _known_plan(source))
        if candidate:
            candidates.append(candidate)
    prototype = workspace / "Prototype.html"
    candidate = _candidate(workspace, prototype, state / "prototypes" / "Prototype.html", "prototype", _known_prototype(prototype))
    if candidate:
        candidates.append(candidate)
    logs = workspace / "debug-logs"
    candidate = _candidate(workspace, logs, state / "logs", "debug_logs", _known_logs(logs))
    if candidate:
        candidates.append(candidate)
    runs_root = state / "runs"
    active_runs = []
    for plan in list(runs_root.glob("*/plan.json"))[:500]:
        data = read_json(plan, {})
        if isinstance(data, dict) and data.get("status") in ("active", "ready_for_review", "needs_changes", "blocked"):
            active_runs.append(str(data.get("run_id") or plan.parent.name))
    run_ids = {path.parent.name for path in runs_root.glob("*/plan.json")}
    orphan_locks = []
    for owner in list((state / "locks").glob("*.json"))[:500]:
        data = read_json(owner, {})
        if isinstance(data, dict) and data.get("run_id") and data["run_id"] not in run_ids:
            orphan_locks.append(owner.name)
    cutoff = datetime.now().astimezone() - timedelta(days=int(config.get("retentionDays", 30)))
    expired = []
    for name in ("environment.json", "scan.json", "project-map.json"):
        path = state / name
        if path.is_file() and datetime.fromtimestamp(path.stat().st_mtime).astimezone() < cutoff:
            expired.append(name)
    return {
        "schema": 1,
        "workspace": str(workspace),
        "layout": _layout(),
        "candidates": candidates,
        "ready": [item["kind"] for item in candidates if item["status"] == "ready"],
        "skipped": [item for item in candidates if item["status"] != "ready"],
        "active_runs": active_runs,
        "orphan_locks": orphan_locks,
        "expired_caches": expired,
        "reminder_needed": bool(candidates or orphan_locks or expired),
        "destructive_cleanup": False,
    }


def tidy_workspace(workspace: Path, apply: bool = False) -> dict[str, Any]:
    workspace = workspace.resolve()
    report = audit_workspace(workspace)
    actions = [item for item in report["candidates"] if item["status"] == "ready"]
    result = {"dry_run": not apply, "planned": actions, "completed": [], "manifest": ""}
    if not apply or not actions:
        return result
    maintenance = ensure_dir(workspace_state(workspace) / "maintenance")
    manifest_path = maintenance / f"{new_id('tidy')}.json"
    manifest = {"schema": 1, "created_at": now_iso(), "workspace": str(workspace), "actions": [], "rolled_back_at": None}
    atomic_write_json(manifest_path, manifest)
    result["manifest"] = str(manifest_path)
    for item in actions:
        current = next(
            (candidate for candidate in audit_workspace(workspace)["candidates"]
             if candidate["status"] == "ready" and candidate["kind"] == item["kind"]
             and candidate["source"] == item["source"] and candidate["target"] == item["target"]),
            None,
        )
        if current is None:
            raise RuntimeError(f"tidy source changed or is no longer fully recognized: {item['source']}; rollback manifest: {manifest_path}")
        item = current
        source = _inside(workspace, workspace / item["source"])
        target = _inside(workspace, workspace / item["target"])
        if not source.exists() or target.exists():
            continue
        before = _tree_hash(source)
        record = {**item, "before_hash": before, "after_hash": "", "moved_at": ""}
        manifest["actions"].append(record)
        atomic_write_json(manifest_path, manifest)
        try:
            ensure_dir(target.parent)
            shutil.move(str(source), str(target))
            record["moved_at"] = now_iso()
            record["after_hash"] = _tree_hash(target)
            atomic_write_json(manifest_path, manifest)
            if record["after_hash"] != before:
                raise RuntimeError(f"hash changed while moving {item['source']}")
            result["completed"].append(record)
        except Exception as exc:
            atomic_write_json(manifest_path, manifest)
            raise RuntimeError(f"tidy stopped; rollback manifest: {manifest_path}; {exc}") from exc
        atomic_write_json(manifest_path, manifest)
    return result


def rollback_tidy(workspace: Path, manifest_path: Path) -> dict[str, Any]:
    workspace = workspace.resolve()
    manifest_path = _inside(workspace, manifest_path)
    maintenance = (workspace_state(workspace) / "maintenance").resolve()
    try:
        manifest_path.relative_to(maintenance)
    except ValueError as exc:
        raise ValueError("rollback manifest must be inside workspace maintenance") from exc
    manifest = read_json(manifest_path, {})
    if not isinstance(manifest, dict) or manifest.get("schema") != 1 or not isinstance(manifest.get("actions"), list):
        raise ValueError("invalid tidy rollback manifest")
    restored = []
    for record in reversed(manifest["actions"]):
        if not record.get("moved_at"):
            continue
        source = _inside(workspace, workspace / record["source"])
        target = _inside(workspace, workspace / record["target"])
        if source.exists():
            raise RuntimeError(f"rollback refuses to overwrite existing source: {record['source']}")
        if not target.exists() or _tree_hash(target) != record.get("after_hash"):
            raise RuntimeError(f"rollback target changed after tidy: {record['target']}")
        ensure_dir(source.parent)
        shutil.move(str(target), str(source))
        restored.append(record["source"])
    manifest["rolled_back_at"] = now_iso()
    atomic_write_json(manifest_path, manifest)
    return {"restored": restored, "manifest": str(manifest_path)}


def maintenance_notice(workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve()
    config = load_plugin_config(workspace)
    if not config.get("workspaceMaintenanceEnabled", True):
        return {"remind": False}
    state_path = workspace_state(workspace) / "maintenance" / "reminder.json"
    previous = read_json(state_path, {})
    if not isinstance(previous, dict):
        previous = {}
    days = int(config.get("workspaceMaintenanceReminderDays", 7))
    last = previous.get("checked_at")
    if last:
        try:
            elapsed = datetime.now().astimezone() - datetime.fromisoformat(last)
            if elapsed < timedelta(days=days):
                return {"remind": False, "next_check_days": days - elapsed.days}
        except ValueError:
            pass
    report = audit_workspace(workspace)
    atomic_write_json(state_path, {"checked_at": now_iso()})
    if not report["reminder_needed"]:
        return {"remind": False}
    return {
        "remind": True,
        "ready": report["ready"],
        "skipped": len(report["skipped"]),
        "orphan_locks": len(report["orphan_locks"]),
        "expired_caches": len(report["expired_caches"]),
        "message": "发现可整理的插件产物或状态；先运行 workspace audit/tidy dry-run，不会自动删除。",
    }
