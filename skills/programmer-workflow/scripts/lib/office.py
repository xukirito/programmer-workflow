"""Optional Anthropic Office runtime diagnostics and hash-safe A-file revisions."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .common import atomic_write_json, ensure_dir, locked, new_id, now_iso, read_json, workspace_state

FORMATS = {
    ".docx": ("word/document.xml", "docx"),
    ".dotx": ("word/document.xml", "docx"),
    ".docm": ("word/document.xml", "docx"),
    ".xlsx": ("xl/workbook.xml", "xlsx"),
    ".xlsm": ("xl/workbook.xml", "xlsx"),
    ".xltx": ("xl/workbook.xml", "xlsx"),
    ".pptx": ("ppt/presentation.xml", "pptx"),
    ".potx": ("ppt/presentation.xml", "pptx"),
    ".pptm": ("ppt/presentation.xml", "pptx"),
}
PYTHON_PACKAGES = {
    "openpyxl": "openpyxl", "pandas": "pandas", "markitdown": "markitdown",
    "python-pptx": "pptx", "Pillow": "PIL", "defusedxml": "defusedxml", "lxml": "lxml",
}
NODE_PACKAGES = ["docx", "pptxgenjs", "react-icons", "react", "react-dom", "sharp"]
COMMANDS = ["node", "npm", "pandoc", "soffice", "libreoffice", "pdftoppm", "zip"]


def _inside(workspace: Path, value: Any) -> Path:
    path = Path(str(value))
    path = path if path.is_absolute() else workspace / path
    path = path.resolve()
    try:
        path.relative_to(workspace.resolve())
    except ValueError as exc:
        raise ValueError(f"Office path must stay inside workspace: {value}") from exc
    return path


def _rel(workspace: Path, path: Path) -> str:
    return path.resolve().relative_to(workspace.resolve()).as_posix()


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _root(workspace: Path) -> Path:
    return workspace_state(workspace) / "office"


def _state_path(workspace: Path, document_id: str) -> Path:
    if not re.match(r"^doc-[A-Za-z0-9-]{4,80}$", document_id):
        raise ValueError("invalid Office document id")
    return _root(workspace) / document_id / "state.json"


def _load_state(workspace: Path, document_id: str) -> dict[str, Any]:
    state = read_json(_state_path(workspace, document_id), {})
    if not isinstance(state, dict) or state.get("schema") != 1:
        raise ValueError(f"Office document state not found: {document_id}")
    return state


def validate_package(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix not in FORMATS:
        raise ValueError(f"unsupported Office extension: {suffix}")
    required, kind = FORMATS[suffix]
    if not path.is_file() or not zipfile.is_zipfile(path):
        raise ValueError("Office output is not a valid OOXML ZIP package")
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if required not in names or "[Content_Types].xml" not in names:
            raise ValueError(f"Office package is missing {required} or [Content_Types].xml")
        for info in archive.infolist():
            normalized = info.filename.replace("\\", "/")
            if normalized.startswith("/") or ".." in normalized.split("/") or ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError(f"unsafe Office package entry: {info.filename}")
        for name in names:
            if name.endswith((".xml", ".rels")):
                try:
                    ElementTree.fromstring(archive.read(name))
                except (ElementTree.ParseError, ValueError) as exc:
                    raise ValueError(f"invalid Office XML part: {name}") from exc
    return {"kind": kind, "required_part": required, "structure": "pass"}


def _python_sites(runtime: Path) -> list[Path]:
    root = runtime / "python"
    sites = [root / "Lib" / "site-packages"]
    sites.extend((root / "lib").glob("python*/site-packages"))
    return [path for path in sites if path.is_dir()]


def office_doctor(workspace: Path) -> dict[str, Any]:
    runtime = _root(workspace) / "runtime"
    sites = _python_sites(runtime)
    python = {
        package: importlib.util.find_spec(module) is not None or any((site / (module + ".py")).is_file() or (site / module).is_dir() for site in sites)
        for package, module in PYTHON_PACKAGES.items()
    }
    node_modules = runtime / "node" / "node_modules"
    node = {package: (node_modules / package).is_dir() for package in NODE_PACKAGES}
    commands = {name: shutil.which(name) for name in COMMANDS}
    missing_python = [name for name, ok in python.items() if not ok]
    missing_node = [name for name, ok in node.items() if not ok]
    missing_commands = [name for name, found in commands.items() if not found and name not in ("soffice", "libreoffice")]
    if not commands.get("soffice") and not commands.get("libreoffice"):
        missing_commands.append("soffice/libreoffice")
    return {
        "core_runtime_unchanged": True,
        "pythonVersionSupported": sys.version_info >= (3, 10),
        "pythonVersionRequirement": "Office scripts require Python 3.10+; core remains Python 3.8+",
        "runtime": str(runtime),
        "python_site_packages": [str(path) for path in sites],
        "python_packages": python,
        "node_packages": node,
        "commands": commands,
        "missing": {"python": missing_python, "node": missing_node, "commands": missing_commands},
        "local_backend_ready": sys.version_info >= (3, 10) and not missing_python and not missing_node and not missing_commands,
        "visual_or_formula_verification": "unavailable" if not commands.get("soffice") and not commands.get("libreoffice") else "available",
        "note": "Optional Office dependencies never affect core memory/orchestration commands.",
    }


def prepare_office(workspace: Path) -> dict[str, Any]:
    runtime = _root(workspace) / "runtime"
    python_dir = runtime / "python"
    python_exe = python_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python_command = sys.executable if sys.version_info >= (3, 10) else "python3.10"
    pip = (
        f'"{python_exe}" -m pip install '
        "openpyxl==3.1.5 pandas==2.2.3 markitdown==0.1.1 python-pptx==1.0.2 "
        "Pillow==11.1.0 defusedxml==0.7.1 lxml==5.3.0"
    )
    npm = (
        f'npm --prefix "{runtime / "node"}" install docx@9.1.1 pptxgenjs@3.12.0 '
        "react-icons@5.4.0 react@19.0.0 react-dom@19.0.0 sharp@0.33.5"
    )
    return {
        "dry_run": True,
        "python_version_supported": sys.version_info >= (3, 10),
        "python_version_requirement": "Use Python 3.10+ for the Office runtime; core commands remain Python 3.8+.",
        "network_or_install_executed": False,
        "commands": [f'"{python_command}" -m venv "{python_dir}"', pip, npm],
        "system_tools_manual": ["pandoc", "LibreOffice (soffice)", "Poppler (pdftoppm)", "Info-ZIP (zip)"],
        "environment": {
            "PYTHONPATH": str(python_dir / "Lib" / "site-packages"),
            "NODE_PATH": str(runtime / "node" / "node_modules"),
        },
        "uninstall": "After user approval, remove only .programmer-workflow/office/runtime; documents and backups stay untouched.",
    }


def begin_office(workspace: Path, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    ensure_dir(_root(workspace))
    with locked(_root(workspace) / ".state.lock"):
        return _begin_office_unlocked(workspace, spec)


def _begin_office_unlocked(workspace: Path, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    if not isinstance(spec, dict):
        raise ValueError("Office begin spec must be an object")
    document_id = str(spec.get("document") or "").strip()
    continuing = bool(document_id)
    new_version = bool(spec.get("new_version", False))
    if document_id:
        state = _load_state(workspace, document_id)
        if state.get("operation"):
            raise ValueError("an Office operation is already active; finish or recover it first")
        current = _inside(workspace, state["current_output"])
        if not current.is_file():
            raise ValueError("current Office output A is missing; restore it before editing")
        base = current
    else:
        source_value = spec.get("source")
        if not source_value:
            raise ValueError("first Office operation needs source")
        base = _inside(workspace, source_value)
        if not base.is_file():
            raise ValueError("Office source does not exist")
        document_id = new_id("doc")
        state = {"schema": 1, "document_id": document_id, "source": _rel(workspace, base), "revision": 0}
    validate_package(base)
    output_value = spec.get("output")
    if new_version and not output_value:
        raise ValueError("explicit new_version requires a distinct output path")
    if output_value:
        output = _inside(workspace, output_value)
    elif continuing:
        output = _inside(workspace, state["current_output"])
    else:
        output = _root(workspace) / document_id / ("output" + base.suffix.lower())
    if output.suffix.lower() != base.suffix.lower():
        raise ValueError("Office output extension must match the current OOXML format")
    if continuing and not new_version and output != base:
        raise ValueError("changing the current A path requires explicit new_version=true")
    if not continuing and output == base:
        raise ValueError("first Office output must differ from the original source")
    if new_version and output == base:
        raise ValueError("new version output must differ from current A")
    if output.exists() and output != base:
        raise ValueError("Office output already exists; choose a new path or continue the documented A file")
    work = _root(workspace) / document_id / f"work-{new_id('op')}{base.suffix.lower()}"
    ensure_dir(work.parent)
    baseline_backup = _root(workspace) / document_id / "backups" / f"{new_id('baseline')}{base.suffix.lower()}"
    ensure_dir(baseline_backup.parent)
    base_hash = _hash(base)
    shutil.copy2(base, baseline_backup)
    shutil.copy2(base, work)
    if _hash(baseline_backup) != base_hash or _hash(work) != base_hash:
        raise ValueError("Office source changed while creating the baseline; no output was modified")
    operation = {
        "base_path": _rel(workspace, base),
        "base_hash": base_hash,
        "baseline_backup": _rel(workspace, baseline_backup),
        "output": _rel(workspace, output),
        "work": _rel(workspace, work),
        "new_version": new_version,
        "started_at": now_iso(),
    }
    state.update({
        "document_id": document_id,
        "current_output": state.get("current_output") or operation["output"],
        "operation": operation,
        "updated_at": now_iso(),
    })
    atomic_write_json(_state_path(workspace, document_id), state)
    return {**state, "read_current_before_edit": True, "edit_work_not_A": True}


def finish_office(workspace: Path, document_id: str, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    ensure_dir(_root(workspace))
    with locked(_root(workspace) / ".state.lock"):
        return _finish_office_unlocked(workspace, document_id, spec)


def _finish_office_unlocked(workspace: Path, document_id: str, spec: Any) -> dict[str, Any]:
    workspace = workspace.resolve()
    state = _load_state(workspace, document_id)
    operation = state.get("operation")
    if not isinstance(operation, dict):
        raise ValueError("no active Office operation")
    verification = spec.get("verification") if isinstance(spec, dict) else None
    if not isinstance(verification, dict) or verification.get("content") is not True or verification.get("structure") is not True:
        raise ValueError("finish requires verification content=true and structure=true")
    verification = dict(verification)
    for key in ("visual", "formula"):
        value = str(verification.get(key, "not_applicable") or "not_applicable").strip().lower()
        if value not in ("pass", "not_run", "not_applicable"):
            raise ValueError(f"{key} verification must be pass, not_run or not_applicable")
        verification[key] = value
    backend = str(spec.get("backend") or "local-anthropic").strip()[:200]
    work = _inside(workspace, operation["work"])
    output = _inside(workspace, operation["output"])
    base = _inside(workspace, operation["base_path"])
    if output.suffix.lower() != work.suffix.lower():
        raise ValueError("Office output extension must match the verified work package")
    validate_package(work)
    if not base.is_file() or _hash(base) != operation["base_hash"]:
        raise ValueError("current A changed during Office operation; re-read and merge before overwriting")
    if output.exists() and output != base:
        raise ValueError("new Office output appeared during operation; refusing to overwrite")
    if zipfile.is_zipfile(base) and zipfile.is_zipfile(work):
        with zipfile.ZipFile(base) as original, zipfile.ZipFile(work) as changed:
            original_vba = {name: original.read(name) for name in original.namelist() if "vba" in name.lower()}
            changed_vba = {name: changed.read(name) for name in changed.namelist() if "vba" in name.lower()}
            if original_vba != changed_vba:
                raise ValueError("VBA/macro parts changed; adding, removing or modifying macros requires explicit native handling")
    backup = _root(workspace) / document_id / "backups" / f"{new_id('backup')}{base.suffix.lower()}"
    ensure_dir(backup.parent)
    shutil.copy2(base, backup)
    if _hash(backup) != operation["base_hash"] or not base.is_file() or _hash(base) != operation["base_hash"]:
        raise ValueError("current A or its backup changed during finish; refusing atomic replacement")
    if output.exists() and output != base:
        raise ValueError("new Office output appeared during finish; refusing to overwrite")
    ensure_dir(output.parent)
    os.replace(str(work), str(output))
    state.update({
        "current_output": _rel(workspace, output),
        "revision": int(state.get("revision") or 0) + 1,
        "current_hash": _hash(output),
        "last_backup": _rel(workspace, backup),
        "backend": backend,
        "verification": verification,
        "operation": None,
        "updated_at": now_iso(),
    })
    atomic_write_json(_state_path(workspace, document_id), state)
    return state


def abort_office(workspace: Path, document_id: str) -> dict[str, Any]:
    workspace = workspace.resolve()
    ensure_dir(_root(workspace))
    with locked(_root(workspace) / ".state.lock"):
        return _abort_office_unlocked(workspace, document_id)


def _abort_office_unlocked(workspace: Path, document_id: str) -> dict[str, Any]:
    workspace = workspace.resolve()
    state = _load_state(workspace, document_id)
    operation = state.get("operation")
    if not isinstance(operation, dict):
        raise ValueError("no active Office operation")
    work = _inside(workspace, operation["work"])
    if work.exists():
        rejected = _root(workspace) / document_id / "rejected" / work.name
        ensure_dir(rejected.parent)
        if rejected.exists():
            raise ValueError("rejected work path already exists; resolve it before aborting")
        shutil.move(str(work), str(rejected))
        state["last_rejected_work"] = _rel(workspace, rejected)
    state["operation"] = None
    state["updated_at"] = now_iso()
    atomic_write_json(_state_path(workspace, document_id), state)
    return state


def office_status(workspace: Path, document_id: str) -> dict[str, Any]:
    state = _load_state(workspace, document_id)
    output = _inside(workspace, state["current_output"])
    return {**state, "output_exists": output.is_file(), "actual_hash": _hash(output) if output.is_file() else None}
