from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
import sys
sys.path.insert(0, str(SCRIPTS))

from lib import feedback, workspace  # noqa: E402
from lib.common import load_plugin_config  # noqa: E402


class WorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TEST_TMP / ("workspace-layout-" + uuid.uuid4().hex)
        self.ws = self.tmp / "ws"
        self.ws.mkdir(parents=True)
        self.old = {key: os.environ.get(key) for key in ("PROGRAMMER_WORKFLOW_HOST", "PROGRAMMER_WORKFLOW_GLOBAL", "PROGRAMMER_WORKFLOW_HOME")}
        os.environ["PROGRAMMER_WORKFLOW_HOST"] = "kimi"
        os.environ["PROGRAMMER_WORKFLOW_GLOBAL"] = str(self.tmp / "global")
        os.environ["PROGRAMMER_WORKFLOW_HOME"] = str(self.tmp / "memory")

    def tearDown(self) -> None:
        for key, value in self.old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_config(self, **values) -> None:
        path = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"]) / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values), encoding="utf-8")

    def generated_plan(self) -> Path:
        path = self.ws / "plan.md"
        path.write_text("# Plan\n这只是执行计划，不会自动执行。\n", encoding="utf-8")
        return path

    def test_audit_and_dry_run_recognize_only_known_outputs(self) -> None:
        self.generated_plan()
        (self.ws / "Prototype.html").write_text('<script id="wc-data">{"kind":"prototype"}</script>', encoding="utf-8")
        logs = self.ws / "debug-logs" / "run"
        logs.mkdir(parents=True)
        (logs / "combined.log").write_text("ok\n", encoding="utf-8")
        (logs / "meta.json").write_text(json.dumps({"command": "python test", "started_at": "now"}), encoding="utf-8")
        (self.ws / "notes.md").write_text("user data", encoding="utf-8")
        report = workspace.audit_workspace(self.ws)
        self.assertEqual(set(report["ready"]), {"plan", "prototype", "debug_logs"})
        dry = workspace.tidy_workspace(self.ws)
        self.assertTrue(dry["dry_run"])
        self.assertTrue((self.ws / "plan.md").exists())
        self.assertTrue((self.ws / "notes.md").exists())
        (self.ws / "plan.html").write_text("user-written plan", encoding="utf-8")
        skipped = workspace.audit_workspace(self.ws)["skipped"]
        self.assertTrue(any(item["status"] == "unrecognized" for item in skipped))

    def test_apply_and_rollback_preserve_hashes_and_unknown_files(self) -> None:
        self.generated_plan()
        (self.ws / "notes.md").write_text("keep", encoding="utf-8")
        result = workspace.tidy_workspace(self.ws, apply=True)
        self.assertFalse(result["dry_run"])
        moved = self.ws / ".programmer-workflow" / "plans" / "plan.md"
        self.assertTrue(moved.is_file())
        self.assertFalse((self.ws / "plan.md").exists())
        self.assertEqual((self.ws / "notes.md").read_text(encoding="utf-8"), "keep")
        restored = workspace.rollback_tidy(self.ws, Path(result["manifest"]))
        self.assertEqual(restored["restored"], ["plan.md"])
        self.assertTrue((self.ws / "plan.md").is_file())
        self.assertFalse(moved.exists())

    def test_mixed_log_tree_is_never_moved(self) -> None:
        run = self.ws / "debug-logs" / "run"
        run.mkdir(parents=True)
        (run / "combined.log").write_text("ok", encoding="utf-8")
        (run / "meta.json").write_text(json.dumps({"command": "test", "started_at": "now"}), encoding="utf-8")
        (run / "user-notes.txt").write_text("unknown user file", encoding="utf-8")
        report = workspace.audit_workspace(self.ws)
        self.assertEqual(report["ready"], [])
        self.assertEqual(report["candidates"][0]["status"], "unrecognized")
        result = workspace.tidy_workspace(self.ws, apply=True)
        self.assertEqual(result["planned"], [])
        self.assertTrue((run / "user-notes.txt").is_file())

    def test_apply_revalidates_source_after_initial_audit(self) -> None:
        plan = self.generated_plan()
        original = workspace.audit_workspace
        calls = {"count": 0}
        def replace_before_move(root):
            calls["count"] += 1
            if calls["count"] == 2:
                plan.write_text("user replacement", encoding="utf-8")
            return original(root)
        with mock.patch.object(workspace, "audit_workspace", side_effect=replace_before_move):
            with self.assertRaisesRegex(RuntimeError, "no longer fully recognized"):
                workspace.tidy_workspace(self.ws, apply=True)
        self.assertEqual(plan.read_text(encoding="utf-8"), "user replacement")
        self.assertFalse((self.ws / ".programmer-workflow" / "plans" / "plan.md").exists())

    def test_post_move_hash_failure_still_records_rollback(self) -> None:
        self.generated_plan()
        with mock.patch.object(workspace, "_tree_hash", side_effect=["before", "after", "after"]):
            with self.assertRaisesRegex(RuntimeError, "hash changed while moving"):
                workspace.tidy_workspace(self.ws, apply=True)
            manifests = list((self.ws / ".programmer-workflow" / "maintenance").glob("tidy-*.json"))
            self.assertEqual(len(manifests), 1)
            document = json.loads(manifests[0].read_text(encoding="utf-8"))
            self.assertTrue(document["actions"][0]["moved_at"])
            self.assertEqual(document["actions"][0]["after_hash"], "after")
            restored = workspace.rollback_tidy(self.ws, manifests[0])
        self.assertEqual(restored["restored"], ["plan.md"])
        self.assertTrue((self.ws / "plan.md").is_file())

    def test_rollback_refuses_changed_target(self) -> None:
        self.generated_plan()
        result = workspace.tidy_workspace(self.ws, apply=True)
        moved = self.ws / ".programmer-workflow" / "plans" / "plan.md"
        moved.write_text("user edit after tidy", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "changed after tidy"):
            workspace.rollback_tidy(self.ws, Path(result["manifest"]))
        self.assertTrue(moved.is_file())
        self.assertFalse((self.ws / "plan.md").exists())

    def test_maintenance_notice_has_cooldown(self) -> None:
        self.generated_plan()
        self.write_config(workspaceMaintenanceEnabled=True, workspaceMaintenanceReminderDays=7)
        first = workspace.maintenance_notice(self.ws)
        second = workspace.maintenance_notice(self.ws)
        self.assertTrue(first["remind"])
        self.assertFalse(second["remind"])

    def test_feedback_opt_in_sanitized_summary_and_unknown_usage(self) -> None:
        disabled = feedback.record_feedback(self.ws, {"execution_path": "direct"})
        self.assertFalse(disabled["recorded"])
        events = self.ws / ".programmer-workflow" / "feedback" / "events.jsonl"
        self.assertFalse(events.exists())
        self.write_config(feedbackEnabled=True)
        recorded = feedback.record_feedback(self.ws, {
            "execution_path": "single_delegate", "requested_model": "strong", "effective_model": "current-session",
            "route_source": "current_session", "fallback_reason": "requested_route_unconfigured",
            "prompt_coach": {"triggered": True, "continued": True}, "prompt": "must never be stored",
        })
        self.assertTrue(recorded["recorded"])
        self.assertNotIn("must never be stored", events.read_text(encoding="utf-8"))
        summary = feedback.summarize_feedback(self.ws)
        self.assertEqual(summary["execution_paths"]["single_delegate"], 1)
        self.assertEqual(summary["fallbacks"]["requested_route_unconfigured"], 1)
        self.assertEqual(summary["usage"]["input_tokens"], "unknown")
        exported = feedback.export_feedback(self.ws)
        self.assertTrue(Path(exported["file"]).is_file())

    def test_plan_cli_uses_runtime_default(self) -> None:
        spec = self.ws / "plan-spec.json"
        spec.write_text(json.dumps({"title": "runtime", "steps": ["verify"]}), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "plan", "--host", "kimi",
             "--workspace", str(self.ws), "--spec", str(spec), "--format", "md"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            env=dict(os.environ),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.ws / ".programmer-workflow" / "plans" / "plan.md").is_file())
        self.assertFalse((self.ws / "plan.md").exists())

    def test_new_output_defaults_are_under_runtime(self) -> None:
        cfg = load_plugin_config(self.ws)
        self.assertEqual(cfg["debugLogDir"], ".programmer-workflow/logs")
        self.assertEqual(cfg["prototypeFile"], ".programmer-workflow/prototypes/Prototype.html")


if __name__ == "__main__":
    unittest.main()
