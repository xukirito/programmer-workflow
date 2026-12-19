"""Local run contracts and cross-agent write coordination.

The host owns model calls. This module owns bounded tickets, result evidence and
same-file serialization. Logical owner locks cover a whole worker turn; the OS
file lock protects their atomic state transitions.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Iterable

from .common import (
    ORCHESTRATION_SPECIALIZATIONS,
    atomic_write_json,
    ensure_dir,
    load_plugin_config,
    locked,
    new_id,
    now_iso,
    read_json,
    relative_posix,
    workspace_state,
)

RUN_ID = re.compile(r"^r-[A-Za-z0-9][A-Za-z0-9_-]{3,80}$")
TICKET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
RESULT_STATUSES = {"completed", "failed", "unresolved"}
TERMINAL = RESULT_STATUSES.union({"blocked", "abandoned"})
VERDICTS = {"pass", "needs_changes", "blocked"}
DESIGN_SIGNALS = {
    "public-contract",
    "cross-module",
    "data-schema",
    "shared-state",
    "state-machine",
    "concurrency",
    "resource-lifecycle",
    "new-extension-point",
    "architecture-change",
}
DESIGN_REFERENCE = "programmer-code-editor/references/maintainability.md"


class OrchestrationError(ValueError):
    pass


class LockBusy(OrchestrationError):
    pass


class HashMismatch(OrchestrationError):
    pass


def file_hash(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except FileNotFoundError:
        return None


def _path(workspace: Path, value: Any) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise OrchestrationError(f"file must be a workspace-relative path: {value!r}")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise OrchestrationError(f"file must not contain '..': {value!r}")
    candidate = (workspace / Path(*parts)).resolve()
    try:
        candidate.relative_to(workspace.resolve())
    except ValueError as exc:
        raise OrchestrationError(f"file escapes workspace: {value!r}") from exc
    return "/".join(parts)


def _paths(workspace: Path, values: Any) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise OrchestrationError("file lists must be arrays")
    result: list[str] = []
    for value in values:
        path = _path(workspace, value)
        if path not in result:
            result.append(path)
    return result


def _strings(values: Any, limit: int = 40) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        raise OrchestrationError("expected an array of strings")
    return [str(value).strip()[:2000] for value in values if str(value).strip()][:limit]


def _design_signals(values: Any) -> list[str]:
    signals = _strings(values, 20)
    unknown = set(signals) - DESIGN_SIGNALS
    if unknown:
        raise OrchestrationError(f"unknown design signals: {', '.join(sorted(unknown))}")
    return signals


def resolve_model_route(workspace: Path, spec: Any) -> dict[str, Any]:
    """Resolve a host-announced route without inferring the session model from config."""
    if not isinstance(spec, dict):
        raise OrchestrationError("route request must be an object")
    config = load_plugin_config(workspace)
    host = str(config.get("host") or "")
    execution_class = str(spec.get("execution_class") or "complex").strip().lower()
    if execution_class not in ("routine", "complex"):
        raise OrchestrationError("execution_class must be routine or complex")
    requested = str(spec.get("requested_model") or "").strip()
    if requested:
        execution_class = "complex"
    current = str(spec.get("current_model") or "").strip() or "current-session"
    raw_available = spec.get("available_models")
    if raw_available is not None and not isinstance(raw_available, list):
        raise OrchestrationError("available_models must be an array when provided")
    available = [str(item).strip() for item in (raw_available or []) if str(item).strip()]
    isolation = bool(spec.get("requires_isolation", False))
    configured = role_route(workspace, execution_class, execution_class)
    base = {
        "requested_model": requested,
        "effective_model": current,
        "route_source": "current_session",
        "fallback_reason": "",
        "model_route": {"provider": "", "model": "", "effort": ""},
        "use_delegate": isolation,
    }
    if host == "kimi":
        if requested:
            if requested in available:
                base.update({
                    "effective_model": requested,
                    "route_source": "secondary_model_pool",
                    "model_route": {"provider": "", "model": requested, "effort": configured.get("effort", "")},
                    "use_delegate": True,
                })
                return base
            if available:
                raise OrchestrationError(
                    f"requested model is not in the secondary_model pool: {requested}; available: {', '.join(available)}"
                )
            base.update({
                "fallback_reason": "requested_route_unconfigured",
                "use_delegate": isolation,
                "notice": f"未配置 {requested} 子 Agent 路由，本次使用当前会话模型。",
            })
            return base
        if configured.get("model"):
            model = configured["model"]
            if model not in available:
                detail = f"available: {', '.join(available)}" if available else "no secondary_model pool was announced"
                raise OrchestrationError(f"configured {execution_class} route is unavailable on Kimi: {model}; {detail}")
            base.update({
                "effective_model": model,
                "route_source": "configured_secondary_model",
                "model_route": {"provider": "", "model": model, "effort": configured.get("effort", "")},
                "use_delegate": True,
            })
        return base
    if requested:
        provider = str(configured.get("provider") or "")
        if host == "dsh" and not provider:
            base["fallback_reason"] = "requested_route_unconfigured"
            base["notice"] = f"未配置 {requested} 子 Agent 路由，本次使用当前会话模型。"
            return base
        base.update({
            "effective_model": requested,
            "route_source": "explicit_host_route",
            "model_route": {"provider": provider, "model": requested, "effort": configured.get("effort", "")},
            "use_delegate": True,
        })
    elif configured.get("model"):
        base.update({
            "effective_model": configured["model"],
            "route_source": "configured_host_route",
            "model_route": {
                "provider": configured.get("provider", ""),
                "model": configured["model"],
                "effort": configured.get("effort", ""),
            },
            "use_delegate": True,
        })
    return base


def triage_task(workspace: Path, spec: Any) -> dict[str, Any]:
    """Normalize explicit task-shape evidence; no model call or hidden size classifier."""
    if not isinstance(spec, dict):
        raise OrchestrationError("triage spec must be an object")
    goal = str(spec.get("goal") or "").strip()
    if not goal:
        raise OrchestrationError("triage goal is required")
    execution_class = str(spec.get("execution_class") or "routine").strip().lower()
    if execution_class not in ("routine", "complex"):
        raise OrchestrationError("execution_class must be routine or complex")
    tickets = spec.get("tickets") or []
    if not isinstance(tickets, list):
        raise OrchestrationError("tickets must be an array")
    separable = bool(spec.get("separable", False))
    requested_model = str(spec.get("requested_model") or "").strip()
    if requested_model:
        execution_class = "complex"
    isolation = bool(spec.get("requires_isolation", False))
    override = str(spec.get("execution_path") or "").strip().lower()
    if override and override not in ("direct", "single_delegate", "run"):
        raise OrchestrationError("execution_path must be direct, single_delegate or run")
    if override == "run" and len(tickets) < 2:
        raise OrchestrationError("a run needs at least two separable tickets")
    route = resolve_model_route(workspace, spec)
    if override:
        path = override
    elif requested_model or isolation:
        path = "single_delegate" if route["use_delegate"] else "direct"
    elif separable and len(tickets) >= 2:
        path = "run"
    else:
        path = "single_delegate" if route["use_delegate"] else "direct"
    mode = load_plugin_config(workspace).get("agentOrchestrationMode", "adaptive")
    if path == "run" and mode == "off":
        path = "single_delegate" if (requested_model or isolation) and route["use_delegate"] else "direct"
        route["notice"] = "完整 Agent 编排已关闭；本次不创建 run，需要用户明确开启后才能编排。"
        route["fallback_reason"] = "orchestration_off"
        if path == "direct":
            route.update({
                "effective_model": str(spec.get("current_model") or "").strip() or "current-session",
                "route_source": "current_session",
                "model_route": {"provider": "", "model": "", "effort": ""},
                "use_delegate": False,
            })
    if path == "run":
        route.update({
            "effective_model": str(spec.get("current_model") or "").strip() or "current-session",
            "route_source": "current_session",
            "model_route": {"provider": "", "model": "", "effort": ""},
        })
    reasons = _strings(spec.get("reasons"), 12)
    if not reasons:
        reasons = {
            "direct": ["one task stays with the current agent unless isolation or a configured route is needed"],
            "single_delegate": ["one bounded delegate is sufficient; no multi-ticket run is required"],
            "run": ["at least two separable tickets justify coordinated execution and one final review"],
        }[path]
    design_signals = _design_signals(spec.get("design_signals"))
    return {
        "schema": 1,
        "goal": goal[:4000],
        "execution_path": path,
        "execution_class": execution_class,
        "ticket_count": len(tickets),
        "separable": separable,
        "risk_flags": _strings(spec.get("risk_flags"), 20),
        "reasons": reasons,
        "uncertainties": _strings(spec.get("uncertainties"), 20),
        "needs_clarification": bool(spec.get("needs_clarification", False)),
        "design_signals": design_signals,
        "required_references": [DESIGN_REFERENCE] if design_signals else [],
        **route,
    }


def record_triage(workspace: Path, spec: Any) -> dict[str, Any]:
    result = triage_task(workspace, spec)
    result["triage_id"] = new_id("t")
    result["created_at"] = now_iso()
    target = workspace_state(workspace) / "triages" / f"{result['triage_id']}.json"
    atomic_write_json(target, result)
    from . import feedback

    feedback.record_feedback(workspace, {
        "execution_path": result["execution_path"],
        "requested_model": result.get("requested_model"),
        "effective_model": result.get("effective_model"),
        "route_source": result.get("route_source"),
        "fallback_reason": result.get("fallback_reason"),
        "ticket_count": result.get("ticket_count", 0),
    })
    result["path"] = str(target)
    return result


def run_dir(workspace: Path, run_id: str) -> Path:
    if not RUN_ID.match(run_id):
        raise OrchestrationError("invalid run id")
    return workspace_state(workspace) / "runs" / run_id


def _load_run(workspace: Path, run_id: str) -> dict[str, Any]:
    path = run_dir(workspace, run_id) / "plan.json"
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("tickets"), list):
        raise OrchestrationError(f"run not found or invalid: {run_id}")
    return data


def _save_run(workspace: Path, data: dict[str, Any]) -> None:
    data["updated_at"] = now_iso()
    atomic_write_json(run_dir(workspace, data["run_id"]) / "plan.json", data)


def _ticket(run: dict[str, Any], ticket_id: str) -> dict[str, Any]:
    for ticket in run["tickets"]:
        if ticket.get("ticket_id") == ticket_id:
            return ticket
    raise OrchestrationError(f"unknown ticket: {ticket_id}")


def _normalize_ticket(workspace: Path, raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise OrchestrationError(f"ticket {index} must be an object")
    ticket_id = str(raw.get("ticket_id") or "").strip()
    if not TICKET_ID.match(ticket_id):
        raise OrchestrationError(f"invalid ticket id: {ticket_id!r}")
    legacy_role = str(raw.get("role") or "").strip().lower()
    specialization = str(raw.get("specialization") or legacy_role).strip().lower()
    if specialization not in ORCHESTRATION_SPECIALIZATIONS:
        raise OrchestrationError(f"ticket {ticket_id}: specialization must be one of {', '.join(ORCHESTRATION_SPECIALIZATIONS)}")
    execution_class = str(raw.get("execution_class") or raw.get("difficulty") or "routine").strip().lower()
    if execution_class not in ("routine", "complex"):
        raise OrchestrationError(f"ticket {ticket_id}: execution_class must be routine or complex")
    goal = str(raw.get("goal") or "").strip()
    if not goal:
        raise OrchestrationError(f"ticket {ticket_id}: goal is required")
    write_files = _paths(workspace, raw.get("write_files"))
    if not write_files:
        raise OrchestrationError(f"ticket {ticket_id}: write_files is required")
    config = load_plugin_config(workspace)
    default_skill = config["agentOrchestrationSkills"][specialization]
    skill = str(raw.get("skill") or default_skill).strip()
    if not skill:
        raise OrchestrationError(f"ticket {ticket_id}: expert skill is required")
    route = raw.get("model_route") or {}
    if not isinstance(route, dict):
        raise OrchestrationError(f"ticket {ticket_id}: model_route must be an object")
    if not any(str(route.get(field) or "").strip() for field in ("provider", "model", "effort")):
        route = role_route(workspace, specialization, execution_class)
    provider = str(route.get("provider") or "").strip()
    model = str(route.get("model") or "").strip()
    host = str(raw.get("host") or config.get("host") or "").strip().lower()
    if host not in ("dsh", "kimi"):
        raise OrchestrationError(f"ticket {ticket_id}: host must be dsh or kimi")
    if bool(provider) != bool(model) and host == "dsh":
        raise OrchestrationError(f"ticket {ticket_id}: DSH provider/model must be paired")
    design_signals = _design_signals(raw.get("design_signals"))
    required_references = _strings(raw.get("required_references"), 20)
    if design_signals and DESIGN_REFERENCE not in required_references:
        required_references.append(DESIGN_REFERENCE)
    return {
        "ticket_id": ticket_id,
        "specialization": specialization,
        "role": specialization,
        "host": host,
        "execution_class": execution_class,
        "difficulty": execution_class,
        "goal": goal[:4000],
        "must_keep": _strings(raw.get("must_keep")),
        "must_not": _strings(raw.get("must_not")),
        "read_files": _paths(workspace, raw.get("read_files")),
        "write_files": write_files,
        "write_dependencies": _strings(raw.get("write_dependencies"), 20),
        "context_refs": _strings(raw.get("context_refs"), 20),
        "design_signals": design_signals,
        "required_references": required_references,
        "skill": skill[:200],
        "model_route": {
            "provider": provider[:200],
            "model": model[:200],
            "effort": str(route.get("effort") or "").strip()[:50],
        },
        "tools": _strings(raw.get("tools"), 30),
        "checks": _strings(raw.get("checks"), 20),
        "done_when": _strings(raw.get("done_when"), 20),
        "status": "pending",
        "attempts": 0,
        "mechanical_failures": 0,
    }


def lead_preference_route(workspace: Path) -> tuple[dict[str, str], list[str]]:
    """Lead always follows the live host session; saved Lead routes never affect a run."""
    return {}, []


def create_run(workspace: Path, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    if load_plugin_config(workspace).get("agentOrchestrationMode", "adaptive") == "off":
        raise OrchestrationError("agentOrchestrationMode is off; the user must explicitly enable full runs before init")
    if not isinstance(spec, dict):
        raise OrchestrationError("run spec must be an object")
    goal = str(spec.get("goal") or "").strip()
    raw_tickets = spec.get("tickets")
    if not goal or not isinstance(raw_tickets, list) or not raw_tickets:
        raise OrchestrationError("run spec needs goal and non-empty tickets")
    difficulty = str(spec.get("difficulty") or "routine").strip().lower()
    if difficulty not in ("routine", "complex"):
        raise OrchestrationError("run difficulty must be routine or complex")
    tickets = []
    for index, raw in enumerate(raw_tickets, 1):
        if isinstance(raw, dict) and not raw.get("difficulty"):
            raw = {**raw, "difficulty": difficulty}
        tickets.append(_normalize_ticket(workspace, raw, index))
    ids = [ticket["ticket_id"] for ticket in tickets]
    if len(ids) != len(set(ids)):
        raise OrchestrationError("ticket ids must be unique")
    known = set(ids)
    earlier: set[str] = set()
    queues: dict[str, list[str]] = {}
    previous: dict[str, str] = {}
    for ticket in tickets:
        dependencies = set(ticket["write_dependencies"])
        unknown = dependencies - known
        if unknown:
            raise OrchestrationError(f"ticket {ticket['ticket_id']}: unknown dependencies: {sorted(unknown)}")
        invalid_order = dependencies - earlier
        if invalid_order:
            raise OrchestrationError(f"ticket {ticket['ticket_id']}: dependencies must refer to earlier tickets: {sorted(invalid_order)}")
        for path in ticket["write_files"]:
            queues.setdefault(path, []).append(ticket["ticket_id"])
            if path in previous:
                dependencies.add(previous[path])
            previous[path] = ticket["ticket_id"]
        ticket["write_dependencies"] = sorted(dependencies)
        earlier.add(ticket["ticket_id"])
    run_id = new_id("r")
    config = load_plugin_config(workspace)
    lead_route, lead_warnings = lead_preference_route(workspace)
    data = {
        "schema": 1,
        "run_id": run_id,
        "title": str(spec.get("title") or "Agent orchestration").strip()[:300],
        "goal": goal[:4000],
        "must_keep": _strings(spec.get("must_keep")),
        "must_not": _strings(spec.get("must_not")),
        "status": "active",
        "difficulty": difficulty,
        "lead_route": lead_route,
        "lead_route_warnings": lead_warnings,
        "reviewer_route": role_route(workspace, "reviewer", "complex"),
        "reviewer_execution_class": "complex",
        "escalation_route": role_route(workspace, "complex"),
        "max_workers": int(config.get("agentOrchestrationMaxWorkers", 3)),
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "tickets": tickets,
        "review_round": 0,
        "rework_count": 0,
    }
    root = run_dir(workspace, run_id)
    ensure_dir(root / "tickets")
    ensure_dir(root / "results")
    atomic_write_json(root / "plan.json", data)
    for ticket in tickets:
        atomic_write_json(root / "tickets" / f"{ticket['ticket_id']}.json", ticket)
    atomic_write_json(root / "locks.json", {"queues": queues, "active": {}, "events": []})
    return status(workspace, run_id)


def _locks_path(workspace: Path, run_id: str) -> Path:
    return run_dir(workspace, run_id) / "locks.json"


def _load_locks(workspace: Path, run_id: str) -> dict[str, Any]:
    data = read_json(_locks_path(workspace, run_id))
    if not isinstance(data, dict):
        raise OrchestrationError("locks.json is missing or invalid")
    data.setdefault("queues", {})
    data.setdefault("active", {})
    data.setdefault("events", [])
    return data


def _lock_root(workspace: Path) -> Path:
    return workspace_state(workspace) / "locks"


def _owner_path(workspace: Path, canonical: str) -> Path:
    key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return _lock_root(workspace) / f"{key}.json"


def _event(locks: dict[str, Any], kind: str, ticket_id: str, paths: Iterable[str], **extra: Any) -> None:
    locks["events"].append({
        "kind": kind,
        "ticket_id": ticket_id,
        "paths": sorted(paths),
        "at": now_iso(),
        **extra,
    })
    locks["events"] = locks["events"][-200:]


def ready_tickets(run: dict[str, Any]) -> list[str]:
    terminal = {ticket["ticket_id"]: ticket.get("status") for ticket in run["tickets"]}
    ready = []
    for ticket in run["tickets"]:
        if ticket.get("status") != "pending":
            continue
        dependencies = ticket.get("write_dependencies") or []
        if all(terminal.get(item) == "completed" for item in dependencies):
            ready.append(ticket["ticket_id"])
    return ready


def _propagate_blocks(run: dict[str, Any]) -> None:
    states = {ticket["ticket_id"]: ticket.get("status") for ticket in run["tickets"]}
    changed = True
    while changed:
        changed = False
        for ticket in run["tickets"]:
            if ticket.get("status") != "pending":
                continue
            failed = [
                dependency for dependency in ticket.get("write_dependencies") or []
                if states.get(dependency) in ("failed", "unresolved", "blocked", "abandoned")
            ]
            if failed:
                ticket["status"] = "blocked"
                ticket["block_reason"] = "dependency did not complete: " + ", ".join(failed)
                states[ticket["ticket_id"]] = "blocked"
                changed = True


def _refresh_run_state(run: dict[str, Any]) -> None:
    _propagate_blocks(run)
    states = [ticket.get("status") for ticket in run["tickets"]]
    if run.get("status") in ("delivered", "abandoned"):
        return
    if states and all(state == "completed" for state in states):
        run["status"] = "ready_for_review"
    elif any(state in ("failed", "unresolved", "blocked", "abandoned") for state in states) and not ready_tickets(run) and not any(state == "active" for state in states):
        run["status"] = "blocked"
    else:
        run["status"] = "active"


def _next_action(run: dict[str, Any], locks: dict[str, Any]) -> str:
    state = run.get("status")
    if state == "ready_for_review":
        return "review"
    if state == "needs_changes":
        return "reopen the affected ticket"
    if state == "delivered":
        return "none"
    if state == "abandoned":
        return "create a new run"
    if locks.get("active"):
        return "record active results, recover a stopped worker, or abandon with --confirm-stopped"
    if state == "blocked":
        return "reopen a failed ticket or abandon the run"
    if ready_tickets(run):
        return "dispatch ready tickets"
    return "inspect ticket state"


def status(workspace: Path, run_id: str) -> dict[str, Any]:
    run = _load_run(workspace, run_id)
    locks = _load_locks(workspace, run_id)
    counts: dict[str, int] = {}
    for ticket in run["tickets"]:
        value = str(ticket.get("status") or "pending")
        counts[value] = counts.get(value, 0) + 1
    return {
        "run_id": run_id,
        "status": run.get("status"),
        "goal": run.get("goal"),
        "difficulty": run.get("difficulty", "routine"),
        "lead_route": run.get("lead_route") or {},
        "lead_route_warnings": list(run.get("lead_route_warnings") or []),
        "reviewer_route": run.get("reviewer_route") or {},
        "counts": counts,
        "ready": ready_tickets(run),
        "blocked": [ticket["ticket_id"] for ticket in run["tickets"] if ticket.get("status") == "blocked"],
        "active_locks": sorted(locks.get("active") or {}),
        "next_action": _next_action(run, locks),
        "review_round": run.get("review_round", 0),
        "rework_count": int(run.get("rework_count") or 0),
        "path": str(run_dir(workspace, run_id)),
    }


def acquire(workspace: Path, run_id: str, ticket_id: str) -> dict[str, Any]:
    workspace = workspace.resolve()
    root = _lock_root(workspace)
    ensure_dir(root)
    with locked(root / ".guard.lock"):
        run = _load_run(workspace, run_id)
        ticket = _ticket(run, ticket_id)
        if ticket_id not in ready_tickets(run):
            raise LockBusy(f"ticket is not ready: {ticket_id}")
        if ticket.get("status") != "pending":
            raise LockBusy(f"ticket is not pending: {ticket_id}")
        active_workers = sum(item.get("status") == "active" for item in run["tickets"])
        if active_workers >= int(run.get("max_workers") or 3):
            raise LockBusy(f"worker concurrency limit reached: {active_workers}")
        locks = _load_locks(workspace, run_id)
        paths = sorted(ticket["write_files"])
        states: dict[str, dict[str, Any]] = {}
        for path in paths:
            queue = locks["queues"].get(path) or []
            if not queue or queue[0] != ticket_id:
                raise LockBusy(f"ticket is not at the front of the write queue: {path}")
            owner_file = _owner_path(workspace, path)
            owner = read_json(owner_file, {})
            if owner:
                if owner.get("run_id") == run_id and owner.get("ticket_id") == ticket_id:
                    states[path] = owner
                    continue
                raise LockBusy(f"file is locked by run={owner.get('run_id')} ticket={owner.get('ticket_id')}: {path}")
            states[path] = {
                "run_id": run_id,
                "ticket_id": ticket_id,
                "canonical_path": path,
                "base_hash": file_hash(workspace / Path(*path.split("/"))),
                "acquired_at": now_iso(),
            }
        written: list[Path] = []
        try:
            for path in paths:
                owner_file = _owner_path(workspace, path)
                if not owner_file.exists():
                    written.append(owner_file)
                atomic_write_json(owner_file, states[path])
                locks["active"][path] = states[path]
        except Exception:
            for owner_file in written:
                owner_file.unlink(missing_ok=True)
            raise
        ticket["status"] = "active"
        atomic_write_json(run_dir(workspace, run_id) / "tickets" / f"{ticket_id}.json", ticket)
        _save_run(workspace, run)
        _event(locks, "acquire", ticket_id, paths)
        atomic_write_json(_locks_path(workspace, run_id), locks)
    return {"run_id": run_id, "ticket_id": ticket_id, "locks": states}


def observe(workspace: Path, run_id: str, ticket_id: str) -> dict[str, str | None]:
    workspace = workspace.resolve()
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        ticket = _ticket(run, ticket_id)
        result = {}
        for path in sorted(ticket["write_files"]):
            owner = read_json(_owner_path(workspace, path), {})
            if owner.get("run_id") != run_id or owner.get("ticket_id") != ticket_id:
                raise LockBusy(f"ticket does not own lock: {path}")
            result[path] = file_hash(workspace / Path(*path.split("/")))
        return result


def release(
    workspace: Path,
    run_id: str,
    ticket_id: str,
    expected: dict[str, str | None] | None = None,
    *,
    confirm_stopped: bool = False,
    recovery: bool = False,
) -> dict[str, Any]:
    workspace = workspace.resolve()
    if recovery and not confirm_stopped:
        raise OrchestrationError("recovery requires confirmation that the worker stopped")
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        ticket = _ticket(run, ticket_id)
        locks = _load_locks(workspace, run_id)
        if recovery and ticket.get("status") == "active":
            ticket["status"] = "unresolved"
            ticket["attempts"] = int(ticket.get("attempts") or 0) + 1
            atomic_write_json(run_dir(workspace, run_id) / "tickets" / f"{ticket_id}.json", ticket)
            _save_run(workspace, run)
        hashes: dict[str, str | None] = {}
        owned = []
        for path in sorted(ticket["write_files"]):
            owner_file = _owner_path(workspace, path)
            owner = read_json(owner_file, {})
            if not owner and path not in locks["active"]:
                continue
            if owner.get("run_id") != run_id or owner.get("ticket_id") != ticket_id:
                raise LockBusy(f"ticket does not own lock: {path}")
            actual = file_hash(workspace / Path(*path.split("/")))
            if expected and path in expected and expected[path] != actual:
                raise HashMismatch(f"file changed outside the expected version: {path}")
            hashes[path] = actual
            owned.append(path)
        if not owned and not recovery:
            raise LockBusy(f"ticket has no active locks: {ticket_id}")
        for path in owned:
            _owner_path(workspace, path).unlink(missing_ok=True)
            locks["active"].pop(path, None)
            queue = locks["queues"].get(path) or []
            if ticket.get("status") in TERMINAL and queue and queue[0] == ticket_id:
                queue.pop(0)
        _event(locks, "recover" if recovery else "release", ticket_id, owned, final_hashes=hashes)
        atomic_write_json(_locks_path(workspace, run_id), locks)
        if recovery:
            _refresh_run_state(run)
            for item in run["tickets"]:
                atomic_write_json(run_dir(workspace, run_id) / "tickets" / f"{item['ticket_id']}.json", item)
            _save_run(workspace, run)
    return {"run_id": run_id, "ticket_id": ticket_id, "released": owned, "final_hashes": hashes}


def record_result(workspace: Path, run_id: str, ticket_id: str, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    if not isinstance(spec, dict):
        raise OrchestrationError("result must be an object")
    result_status = str(spec.get("status") or "").strip().lower()
    if result_status not in RESULT_STATUSES:
        raise OrchestrationError("result status must be completed, failed or unresolved")
    checks = spec.get("checks")
    if not isinstance(checks, list):
        raise OrchestrationError("result checks must be an array")
    normalized_checks = []
    for check in checks[:30]:
        if not isinstance(check, dict):
            raise OrchestrationError("each check must be an object")
        state = str(check.get("status") or "").strip().lower()
        if state not in ("pass", "fail", "skipped"):
            raise OrchestrationError("check status must be pass, fail or skipped")
        normalized_checks.append({
            "command": str(check.get("command") or "")[:2000],
            "status": state,
            "detail": str(check.get("detail") or "")[:2000],
        })
    if result_status == "completed" and (not normalized_checks or any(item["status"] != "pass" for item in normalized_checks)):
        raise OrchestrationError("completed results need at least one check and all checks must pass")
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        ticket = _ticket(run, ticket_id)
        if ticket.get("status") != "active":
            raise OrchestrationError(f"ticket must own an active worker turn: {ticket_id}")
        owner_states = {}
        for path in ticket["write_files"]:
            owner = read_json(_owner_path(workspace, path), {})
            if owner.get("run_id") != run_id or owner.get("ticket_id") != ticket_id:
                raise LockBusy(f"cannot record result without write ownership: {path}")
            owner_states[path] = owner
        reported_files = spec.get("actual_files")
        actual_files = list(ticket["write_files"]) if reported_files is None else _paths(workspace, reported_files)
        expected_files = list(ticket["write_files"])
        unexpected = set(actual_files) - set(expected_files)
        if unexpected:
            raise OrchestrationError(f"worker reported files outside its write scope: {sorted(unexpected)}")
        missing = set(expected_files) - set(actual_files)
        if missing:
            raise OrchestrationError(
                "worker must report every write_files entry with its final hash; missing: "
                + ", ".join(sorted(missing))
            )
        # Record evidence in ticket order so a reordered report cannot hide a file.
        actual_files = expected_files
        result = {
            "ticket_id": ticket_id,
            "status": result_status,
            "summary": str(spec.get("summary") or "")[:4000],
            "unresolved": str(spec.get("unresolved") or "")[:4000],
            "actual_files": actual_files,
            "hashes": {path: file_hash(workspace / Path(*path.split("/"))) for path in actual_files},
            "base_hashes": {path: (owner_states.get(path) or {}).get("base_hash") for path in actual_files},
            "checks": normalized_checks,
            "recorded_at": now_iso(),
        }
        ticket["status"] = result_status
        ticket["attempts"] = int(ticket.get("attempts") or 0) + 1
        ticket["mechanical_failures"] = int(ticket.get("mechanical_failures") or 0) + sum(
            item["status"] == "fail" for item in normalized_checks
        )
        root = run_dir(workspace, run_id)
        atomic_write_json(root / "results" / f"{ticket_id}.json", result)
        atomic_write_json(root / "tickets" / f"{ticket_id}.json", ticket)
        _save_run(workspace, run)
    release(workspace, run_id, ticket_id)
    _refresh_run_state(run)
    root = run_dir(workspace, run_id)
    for ticket in run["tickets"]:
        atomic_write_json(root / "tickets" / f"{ticket['ticket_id']}.json", ticket)
    _save_run(workspace, run)
    return result


def record_review(workspace: Path, run_id: str, spec: Any, max_rework: int = 1) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise OrchestrationError("review must be an object")
    verdict = str(spec.get("verdict") or "").strip().lower()
    if verdict not in VERDICTS:
        raise OrchestrationError("verdict must be pass, needs_changes or blocked")
    run = _load_run(workspace, run_id)
    if run.get("status") != "ready_for_review" or any(ticket.get("status") != "completed" for ticket in run["tickets"]):
        raise OrchestrationError("semantic review requires a ready_for_review run with every ticket completed")
    expected_route = run.get("reviewer_route") or {}
    if expected_route.get("model"):
        actual_route = spec.get("model_route")
        if not isinstance(actual_route, dict):
            raise OrchestrationError("review requires the actual reviewer model_route")
        for field in ("provider", "model", "effort"):
            expected = str(expected_route.get(field) or "")
            actual = str(actual_route.get(field) or "")
            if expected and actual != expected:
                raise OrchestrationError(f"reviewer {field} does not match the configured route")
    path_results: dict[str, list[dict[str, Any]]] = {}
    for ticket in run["tickets"]:
        result = read_json(run_dir(workspace, run_id) / "results" / f"{ticket['ticket_id']}.json", {})
        checks = result.get("checks") or []
        if not checks or any(item.get("status") != "pass" for item in checks):
            raise OrchestrationError(f"mechanical evidence is incomplete: {ticket['ticket_id']}")
        if set(result.get("actual_files") or []) != set(ticket.get("write_files") or []):
            raise OrchestrationError(
                f"result evidence must cover every write_files entry; rerun the ticket: {ticket['ticket_id']}"
            )
        for path in result.get("actual_files") or []:
            path_results.setdefault(path, []).append(result)
    for path, results in path_results.items():
        for index, result in enumerate(results):
            final_hash = (result.get("hashes") or {}).get(path)
            if index + 1 < len(results):
                next_base = (results[index + 1].get("base_hashes") or {}).get(path)
                if next_base is not None and final_hash != next_base:
                    run["status"] = "needs_changes"
                    _save_run(workspace, run)
                    raise HashMismatch(f"same-file hash chain is broken; reopen the affected tickets: {path}")
                continue
            current = file_hash(workspace / Path(*path.split("/")))
            if current != final_hash:
                run["status"] = "needs_changes"
                _save_run(workspace, run)
                raise HashMismatch(f"files changed after result recording; reopen the affected ticket: {path}")
    # `review_round` is an audit counter (it counts every recorded review).
    # Rework is bounded by the independent reopen counter, not by review rounds.
    if verdict == "needs_changes" and int(run.get("rework_count") or 0) >= max_rework:
        run["status"] = "blocked"
        _save_run(workspace, run)
        raise OrchestrationError("rework limit reached; human decision required")
    run["review_round"] = int(run.get("review_round") or 0) + 1
    run["status"] = "delivered" if verdict == "pass" else ("needs_changes" if verdict == "needs_changes" else "blocked")
    review = {
        "verdict": verdict,
        "issues": spec.get("issues") if isinstance(spec.get("issues"), list) else [],
        "summary": str(spec.get("summary") or "")[:4000],
        "round": run["review_round"],
        "reviewed_at": now_iso(),
    }
    atomic_write_json(run_dir(workspace, run_id) / "review.json", review)
    from . import feedback

    actual_route = spec.get("model_route") if isinstance(spec.get("model_route"), dict) else {}
    feedback.record_feedback(workspace, {
        "execution_path": "run",
        "effective_model": actual_route.get("model") or "current-session",
        "route_source": "configured_host_route" if actual_route.get("model") else "current_session",
        "ticket_count": len(run.get("tickets") or []),
        "checks_passed": len(run.get("tickets") or []),
        "rework_count": run.get("rework_count", 0),
        "review_verdict": verdict,
    })
    _save_run(workspace, run)
    return review


def reopen(workspace: Path, run_id: str, ticket_id: str, max_rework: int = 1) -> dict[str, Any]:
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        if run.get("status") not in ("needs_changes", "blocked"):
            raise OrchestrationError("only needs_changes or blocked runs can reopen tickets")
        rework_count = int(run.get("rework_count") or 0)
        if rework_count >= max_rework:
            if run.get("status") == "needs_changes":
                run["status"] = "blocked"
                _save_run(workspace, run)
            raise OrchestrationError("rework limit reached; human decision required")
        if any(ticket.get("status") == "active" for ticket in run["tickets"]):
            raise LockBusy("cannot reopen while another ticket is active")
        target = _ticket(run, ticket_id)
        if target.get("status") not in ("completed", "failed", "unresolved", "blocked"):
            raise OrchestrationError(f"ticket cannot be reopened from {target.get('status')}")
        affected = {ticket_id}
        changed = True
        while changed:
            changed = False
            for ticket in run["tickets"]:
                current = ticket["ticket_id"]
                if current in affected:
                    continue
                depends = bool(set(ticket.get("write_dependencies") or []).intersection(affected))
                overlaps = any(
                    ticket["ticket_id"] != other_id and set(ticket["write_files"]).intersection(_ticket(run, other_id)["write_files"])
                    for other_id in list(affected)
                )
                if depends or overlaps or (ticket.get("status") == "blocked" and depends):
                    affected.add(current)
                    changed = True
        root = run_dir(workspace, run_id)
        history = root / "results" / "history"
        ensure_dir(history)
        locks = _load_locks(workspace, run_id)
        affected_paths = set()
        for ticket in run["tickets"]:
            if ticket["ticket_id"] not in affected:
                continue
            old_result = root / "results" / f"{ticket['ticket_id']}.json"
            if old_result.exists():
                atomic_write_json(history / f"{ticket['ticket_id']}-{new_id('h')}.json", read_json(old_result))
                old_result.unlink()
            ticket["status"] = "pending"
            ticket.pop("block_reason", None)
            affected_paths.update(ticket["write_files"])
        for path in affected_paths:
            locks["queues"][path] = [
                ticket["ticket_id"] for ticket in run["tickets"]
                if path in ticket["write_files"] and ticket["ticket_id"] in affected
            ]
        _event(locks, "reopen", ticket_id, sorted(affected_paths), affected_tickets=sorted(affected))
        atomic_write_json(_locks_path(workspace, run_id), locks)
        run["status"] = "active"
        run["rework_count"] = rework_count + 1
        for ticket in run["tickets"]:
            atomic_write_json(root / "tickets" / f"{ticket['ticket_id']}.json", ticket)
        _save_run(workspace, run)
    return {"run_id": run_id, "reopened": sorted(affected), "status": status(workspace, run_id)}


def abandon(
    workspace: Path,
    run_id: str,
    ticket_id: str | None = None,
    *,
    reason: str = "",
    confirm_stopped: bool = False,
) -> dict[str, Any]:
    if not confirm_stopped:
        raise OrchestrationError("abandon requires --confirm-stopped")
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        target_ids = {ticket["ticket_id"] for ticket in run["tickets"] if ticket.get("status") not in TERMINAL}
        if not ticket_id:
            # `delivered`/`ready_for_review` are completed outcomes. Refuse to
            # erase them: a delivered run needs a new run, not an abandon.
            if run.get("status") in ("delivered", "ready_for_review"):
                raise OrchestrationError(
                    f"run is {run['status']}; abandon would erase a completed delivery. Create a new run instead."
                )
            if not target_ids:
                return {
                    "run_id": run_id,
                    "tickets": [],
                    "released": [],
                    "changed": False,
                    "reason": "no non-terminal tickets; run state unchanged",
                    "status": status(workspace, run_id),
                }
        if ticket_id:
            target = _ticket(run, ticket_id)
            if target.get("status") in ("completed", "abandoned"):
                raise OrchestrationError(f"ticket cannot be abandoned from {target.get('status')}")
            target_ids = {ticket_id}
            changed = True
            while changed:
                changed = False
                for ticket in run["tickets"]:
                    if ticket["ticket_id"] not in target_ids and set(ticket.get("write_dependencies") or []).intersection(target_ids):
                        target_ids.add(ticket["ticket_id"])
                        changed = True
        root = run_dir(workspace, run_id)
        locks = _load_locks(workspace, run_id)
        released = []
        for ticket in run["tickets"]:
            if ticket["ticket_id"] not in target_ids:
                continue
            status_changed = ticket.get("status") != "completed"
            if status_changed:
                ticket["status"] = "abandoned" if ticket["ticket_id"] == ticket_id or not ticket_id else "blocked"
                ticket["block_reason"] = reason or "abandoned by user/lead"
            for path in ticket["write_files"]:
                owner_file = _owner_path(workspace, path)
                owner = read_json(owner_file, {})
                owned = (
                    str(owner.get("run_id") or "") == run_id
                    and str(owner.get("ticket_id") or "") == str(ticket["ticket_id"])
                )
                if owned:
                    owner_file.unlink(missing_ok=True)
                    released.append(path)
                active_entry = locks["active"].get(path) or {}
                active_owned = (
                    str(active_entry.get("run_id") or "") == run_id
                    and str(active_entry.get("ticket_id") or "") == str(ticket["ticket_id"])
                )
                # Never drop another ticket's active lock: a pending ticket may
                # share the path with a live worker and must leave its record.
                if owned or active_owned:
                    locks["active"].pop(path, None)
                if status_changed:
                    queue = locks["queues"].get(path) or []
                    locks["queues"][path] = [item for item in queue if item not in target_ids]
            _event(locks, "abandon", ticket["ticket_id"], ticket["write_files"], reason=reason)
            atomic_write_json(root / "tickets" / f"{ticket['ticket_id']}.json", ticket)
        if ticket_id:
            _propagate_blocks(run)
            _refresh_run_state(run)
        else:
            run["status"] = "abandoned"
        run["abandon_reason"] = str(reason or "")[:2000]
        atomic_write_json(_locks_path(workspace, run_id), locks)
        _save_run(workspace, run)
    return {"run_id": run_id, "tickets": sorted(target_ids), "released": sorted(set(released)), "status": status(workspace, run_id)}


def clear_locks(workspace: Path, run_id: str) -> dict[str, Any]:
    """Clear only the stale owner locks that one run actually owns.

    This is a lock-maintenance action, not an abandon: run/ticket status and the
    write queues stay untouched. A live worker turn always has an `active`
    ticket, so refusing active runs prevents clearing a lock under a worker.
    """
    workspace = workspace.resolve()
    with locked(_lock_root(workspace) / ".guard.lock"):
        run = _load_run(workspace, run_id)
        active_tickets = [ticket["ticket_id"] for ticket in run["tickets"] if ticket.get("status") == "active"]
        if active_tickets:
            raise OrchestrationError(
                "run still has an active worker ticket ("
                + ", ".join(sorted(active_tickets))
                + "); recover it with --confirm-stopped or abandon it before clearing locks"
            )
        ticket_ids = {ticket["ticket_id"] for ticket in run["tickets"]}
        locks = _load_locks(workspace, run_id)
        cleared: list[str] = []
        root = _lock_root(workspace)
        if root.exists():
            for owner_file in sorted(root.glob("*.json")):
                owner = read_json(owner_file)
                if not isinstance(owner, dict):
                    continue
                if str(owner.get("run_id") or "") != run_id:
                    continue
                if str(owner.get("ticket_id") or "") not in ticket_ids:
                    continue
                canonical = str(owner.get("canonical_path") or "")
                owner_file.unlink(missing_ok=True)
                if canonical:
                    cleared.append(canonical)
        for path, entry in list(locks["active"].items()):
            if not isinstance(entry, dict):
                continue
            if str(entry.get("run_id") or "") == run_id and str(entry.get("ticket_id") or "") in ticket_ids:
                locks["active"].pop(path, None)
                if path not in cleared:
                    cleared.append(path)
        _event(locks, "clear-locks", "", cleared, scope="run")
        atomic_write_json(_locks_path(workspace, run_id), locks)
    ordered = sorted(set(cleared))
    return {
        "run_id": run_id,
        "cleared": ordered,
        "count": len(ordered),
        "changed": bool(ordered),
        "status": status(workspace, run_id),
    }


def list_locks(workspace: Path, run_id: str | None = None) -> dict[str, Any]:
    items = []
    root = _lock_root(workspace)
    if root.exists():
        for path in sorted(root.glob("*.json")):
            owner = read_json(path)
            if not isinstance(owner, dict) or (run_id and owner.get("run_id") != run_id):
                continue
            items.append({
                "path": owner.get("canonical_path"),
                "run_id": owner.get("run_id"),
                "ticket_id": owner.get("ticket_id"),
                "acquired_at": owner.get("acquired_at"),
                "base_hash": owner.get("base_hash"),
            })
    return {"locks": items, "count": len(items)}


def should_escalate(workspace: Path, run_id: str, ticket_id: str) -> bool:
    ticket = _ticket(_load_run(workspace, run_id), ticket_id)
    return ticket.get("status") == "unresolved" or int(ticket.get("mechanical_failures") or 0) >= 2


def role_route(workspace: Path, role: str, difficulty: str = "routine") -> dict[str, str]:
    requested_role = str(role or "").strip().lower()
    if difficulty not in ("routine", "complex"):
        raise OrchestrationError("difficulty must be routine or complex")
    aliases = {"code": "code", "docs": "docs", "prototype": "prototype", "reviewer": "reviewer"}
    if requested_role in aliases:
        specialization = aliases[requested_role]
        execution_class = "complex" if requested_role == "reviewer" else difficulty
    elif requested_role in ("routine", "complex"):
        specialization = ""
        execution_class = requested_role
    elif requested_role == "escalation":
        specialization = ""
        execution_class = "complex"
    elif requested_role == "lead":
        specialization = ""
        execution_class = "lead"
    else:
        raise OrchestrationError(f"unknown role or specialization: {role}")
    config = load_plugin_config(workspace)
    route = dict(config["agentOrchestrationRoles"][execution_class])
    selected_role = execution_class
    if route["provider"] and not route["model"]:
        raise OrchestrationError(f"role {selected_role}: provider requires a model")
    if config.get("host") == "dsh" and route["model"] and not route["provider"]:
        raise OrchestrationError(f"role {selected_role}: DSH provider/model must be paired")
    route["requested_role"] = requested_role
    route["selected_role"] = selected_role
    route["difficulty"] = execution_class if execution_class in ("routine", "complex") else "routine"
    route["execution_class"] = execution_class
    route["specialization"] = specialization
    route["skill"] = config["agentOrchestrationSkills"].get(specialization, "") if specialization else ""
    return route
