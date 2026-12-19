from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib import orchestration as o  # noqa: E402


class OrchestrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TEST_TMP / ("orchestration-" + uuid.uuid4().hex)
        self.ws = self.tmp / "workspace"
        self.ws.mkdir(parents=True)
        self.old = {key: os.environ.get(key) for key in ("PROGRAMMER_WORKFLOW_HOST", "PROGRAMMER_WORKFLOW_GLOBAL", "PROGRAMMER_WORKFLOW_HOME")}
        os.environ["PROGRAMMER_WORKFLOW_HOST"] = "kimi"
        os.environ["PROGRAMMER_WORKFLOW_GLOBAL"] = str(self.tmp / "global")
        os.environ["PROGRAMMER_WORKFLOW_HOME"] = str(self.tmp / "memory")
        (self.ws / "shared.txt").write_text("base\n", encoding="utf-8")

    def tearDown(self) -> None:
        for key, value in self.old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.tmp, ignore_errors=True)

    def create(self, tickets=None):
        return o.create_run(self.ws, {
            "goal": "preserve both changes",
            "tickets": tickets or [
                {"ticket_id": "first", "role": "code", "goal": "add first", "write_files": ["shared.txt"]},
                {"ticket_id": "second", "role": "code", "goal": "add second", "write_files": ["shared.txt"]},
            ],
        })

    def complete(self, run_id, ticket, text):
        o.record_result(self.ws, run_id, ticket, {
            "status": "completed",
            "summary": text,
            "checks": [{"command": "focused regression", "status": "pass"}],
        })

    def test_same_file_workers_serialize_and_keep_latest_hash(self) -> None:
        run = self.create()
        run_id = run["run_id"]
        self.assertEqual(run["ready"], ["first"])
        acquired = o.acquire(self.ws, run_id, "first")
        base_hash = acquired["locks"]["shared.txt"]["base_hash"]
        self.assertEqual(base_hash, o.file_hash(self.ws / "shared.txt"))
        with self.assertRaises(o.LockBusy):
            o.acquire(self.ws, run_id, "second")
        (self.ws / "shared.txt").write_text("base\nfirst\n", encoding="utf-8")
        observed = o.observe(self.ws, run_id, "first")
        self.complete(run_id, "first", "first added")
        self.assertEqual(o.status(self.ws, run_id)["ready"], ["second"])
        second = o.acquire(self.ws, run_id, "second")
        self.assertEqual(second["locks"]["shared.txt"]["base_hash"], observed["shared.txt"])
        (self.ws / "shared.txt").write_text("base\nfirst\nsecond\n", encoding="utf-8")
        self.complete(run_id, "second", "second added")
        o.record_review(self.ws, run_id, {"verdict": "pass"})
        text = (self.ws / "shared.txt").read_text(encoding="utf-8")
        self.assertIn("first", text)
        self.assertIn("second", text)
        self.assertEqual(o.status(self.ws, run_id)["status"], "delivered")

    def test_multifile_acquire_rolls_back_on_conflict(self) -> None:
        (self.ws / "a.txt").write_text("a", encoding="utf-8")
        (self.ws / "b.txt").write_text("b", encoding="utf-8")
        run = self.create([{"ticket_id": "multi", "role": "code", "goal": "edit both", "write_files": ["b.txt", "a.txt"]}])
        owner = o._owner_path(self.ws, "b.txt")
        owner.parent.mkdir(parents=True, exist_ok=True)
        owner.write_text(json.dumps({"run_id": "other", "ticket_id": "busy"}), encoding="utf-8")
        with self.assertRaises(o.LockBusy):
            o.acquire(self.ws, run["run_id"], "multi")
        self.assertEqual(o._owner_path(self.ws, "a.txt").exists(), False)
        self.assertEqual(json.loads(owner.read_text(encoding="utf-8"))["ticket_id"], "busy")

    def test_hash_mismatch_keeps_lock_and_recovery_requires_stopped_worker(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "edit", "write_files": ["shared.txt"]}])
        o.acquire(self.ws, run["run_id"], "one")
        (self.ws / "shared.txt").write_text("external\n", encoding="utf-8")
        with self.assertRaises(o.HashMismatch):
            o.release(self.ws, run["run_id"], "one", {"shared.txt": "0" * 64})
        self.assertEqual(o.observe(self.ws, run["run_id"], "one")["shared.txt"], o.file_hash(self.ws / "shared.txt"))
        with self.assertRaises(o.OrchestrationError):
            o.release(self.ws, run["run_id"], "one", recovery=True)
        o.release(self.ws, run["run_id"], "one", recovery=True, confirm_stopped=True)
        self.assertEqual(o.status(self.ws, run["run_id"])["active_locks"], [])

    def test_mechanical_gate_escalation_and_rework_limit(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "edit", "write_files": ["shared.txt"]}])
        with self.assertRaises(o.OrchestrationError):
            o.record_review(self.ws, run["run_id"], {"verdict": "pass"})
        o.acquire(self.ws, run["run_id"], "one")
        o.record_result(self.ws, run["run_id"], "one", {
            "status": "unresolved",
            "checks": [{"command": "one", "status": "fail"}, {"command": "two", "status": "fail"}],
        })
        self.assertTrue(o.should_escalate(self.ws, run["run_id"], "one"))
        with self.assertRaises(o.OrchestrationError):
            o.record_result(self.ws, run["run_id"], "one", {"status": "completed", "checks": []})

    def test_result_requires_ownership_and_dependencies_cannot_point_forward(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        with self.assertRaisesRegex(o.OrchestrationError, "active worker"):
            o.record_result(self.ws, run["run_id"], "one", {
                "status": "completed", "checks": [{"command": "check", "status": "pass"}],
            })
        with self.assertRaisesRegex(o.OrchestrationError, "earlier tickets"):
            self.create([
                {"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"], "write_dependencies": ["two"]},
                {"ticket_id": "two", "role": "code", "goal": "two", "write_files": ["shared.txt"]},
            ])

    def test_worker_concurrency_limit_is_enforced(self) -> None:
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({"agentOrchestrationMaxWorkers": 1}), encoding="utf-8")
        (self.ws / "other.txt").write_text("other", encoding="utf-8")
        run = self.create([
            {"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]},
            {"ticket_id": "two", "role": "code", "goal": "two", "write_files": ["other.txt"]},
        ])
        o.acquire(self.ws, run["run_id"], "one")
        with self.assertRaisesRegex(o.LockBusy, "concurrency"):
            o.acquire(self.ws, run["run_id"], "two")

    def test_failure_blocks_downstream_and_abandon_cleans_locks(self) -> None:
        run = self.create()
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "first")
        o.record_result(self.ws, run_id, "first", {
            "status": "failed", "checks": [{"command": "focused", "status": "fail"}],
        })
        state = o.status(self.ws, run_id)
        self.assertEqual(state["status"], "blocked")
        self.assertEqual(state["blocked"], ["second"])
        self.assertEqual(state["ready"], [])
        self.assertEqual(o.list_locks(self.ws)["count"], 0)
        # Every ticket is already terminal, so a run-level abandon has no target
        # and must keep the blocked run state instead of erasing it.
        result = o.abandon(self.ws, run_id, reason="stop failed run", confirm_stopped=True)
        self.assertFalse(result["changed"])
        self.assertEqual(o.status(self.ws, run_id)["status"], "blocked")
        new_run = self.create([{"ticket_id": "new", "role": "code", "goal": "new", "write_files": ["shared.txt"]}])
        self.assertIn("shared.txt", o.acquire(self.ws, new_run["run_id"], "new")["locks"])

    def test_abandon_active_ticket_releases_discoverable_lock(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        o.acquire(self.ws, run["run_id"], "one")
        self.assertEqual(o.list_locks(self.ws, run["run_id"])["count"], 1)
        with self.assertRaises(o.OrchestrationError):
            o.abandon(self.ws, run["run_id"])
        o.abandon(self.ws, run["run_id"], reason="worker stopped", confirm_stopped=True)
        self.assertEqual(o.list_locks(self.ws)["count"], 0)

    def test_hash_drift_reopen_and_bounded_rework(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "one")
        (self.ws / "shared.txt").write_text("v1\n", encoding="utf-8")
        self.complete(run_id, "one", "v1")
        o.record_review(self.ws, run_id, {"verdict": "needs_changes"})
        o.reopen(self.ws, run_id, "one", max_rework=2)
        o.acquire(self.ws, run_id, "one")
        (self.ws / "shared.txt").write_text("v2\n", encoding="utf-8")
        self.complete(run_id, "one", "v2")
        (self.ws / "shared.txt").write_text("external\n", encoding="utf-8")
        with self.assertRaises(o.HashMismatch):
            o.record_review(self.ws, run_id, {"verdict": "pass"})
        o.reopen(self.ws, run_id, "one", max_rework=2)
        self.assertEqual(o.status(self.ws, run_id)["rework_count"], 2)
        o.acquire(self.ws, run_id, "one")
        self.complete(run_id, "one", "external reviewed")
        o.record_review(self.ws, run_id, {"verdict": "pass"})
        with self.assertRaises(o.OrchestrationError):
            o.record_review(self.ws, run_id, {"verdict": "pass"})

    def test_reopen_limit_uses_independent_rework_count_and_archives_results(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "one")
        (self.ws / "shared.txt").write_text("v1\n", encoding="utf-8")
        self.complete(run_id, "one", "v1")
        # A review round does not itself consume rework budget.
        o.record_review(self.ws, run_id, {"verdict": "needs_changes"})
        self.assertEqual(o.status(self.ws, run_id)["rework_count"], 0)
        o.reopen(self.ws, run_id, "one", max_rework=1)
        self.assertEqual(o.status(self.ws, run_id)["rework_count"], 1)
        history = list((o.run_dir(self.ws, run_id) / "results" / "history").glob("one-*.json"))
        self.assertEqual(len(history), 1, "the replaced result must stay archived")
        archived = json.loads(history[0].read_text(encoding="utf-8"))
        self.assertEqual(archived["summary"], "v1")
        o.acquire(self.ws, run_id, "one")
        (self.ws / "shared.txt").write_text("v2\n", encoding="utf-8")
        self.complete(run_id, "one", "v2")
        with self.assertRaisesRegex(o.OrchestrationError, "rework limit"):
            o.record_review(self.ws, run_id, {"verdict": "needs_changes"})
        self.assertEqual(o.status(self.ws, run_id)["status"], "blocked")
        with self.assertRaisesRegex(o.OrchestrationError, "rework limit"):
            o.reopen(self.ws, run_id, "one", max_rework=1)
        document = o._load_run(self.ws, run_id)
        self.assertEqual(document["rework_count"], 1)
        self.assertEqual(document["review_round"], 1, "review_round stays an audit counter")
        self.assertEqual(o.status(self.ws, run_id)["status"], "blocked")

    def test_actual_files_must_cover_every_write_file(self) -> None:
        (self.ws / "a.txt").write_text("a\n", encoding="utf-8")
        (self.ws / "b.txt").write_text("b\n", encoding="utf-8")
        run = self.create([{
            "ticket_id": "one", "role": "code", "goal": "edit both",
            "write_files": ["a.txt", "b.txt"],
        }])
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "one")
        with self.assertRaisesRegex(o.OrchestrationError, r"missing: b\.txt"):
            o.record_result(self.ws, run_id, "one", {
                "status": "completed", "summary": "only a",
                "actual_files": ["a.txt"],
                "checks": [{"command": "focused", "status": "pass"}],
            })
        with self.assertRaisesRegex(o.OrchestrationError, "missing"):
            o.record_result(self.ws, run_id, "one", {
                "status": "completed", "summary": "nothing reported",
                "actual_files": [],
                "checks": [{"command": "focused", "status": "pass"}],
            })
        (self.ws / "a.txt").write_text("a changed\n", encoding="utf-8")
        (self.ws / "b.txt").write_text("b changed\n", encoding="utf-8")
        result = o.record_result(self.ws, run_id, "one", {
            "status": "completed", "summary": "both",
            "actual_files": ["b.txt", "a.txt"],
            "checks": [{"command": "focused", "status": "pass"}],
        })
        self.assertEqual(result["actual_files"], ["a.txt", "b.txt"])
        self.assertEqual(set(result["hashes"]), {"a.txt", "b.txt"})
        self.assertEqual(set(result["base_hashes"]), {"a.txt", "b.txt"})
        # A file omitted from the report cannot later drift past the review.
        (self.ws / "b.txt").write_text("external drift\n", encoding="utf-8")
        with self.assertRaises(o.HashMismatch):
            o.record_review(self.ws, run_id, {"verdict": "pass"})
        self.assertEqual(o.status(self.ws, run_id)["status"], "needs_changes")

    def test_abandon_delivered_and_ready_for_review_keep_status(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "one")
        self.complete(run_id, "one", "done")
        self.assertEqual(o.status(self.ws, run_id)["status"], "ready_for_review")
        with self.assertRaisesRegex(o.OrchestrationError, "completed delivery"):
            o.abandon(self.ws, run_id, reason="mistake", confirm_stopped=True)
        self.assertEqual(o.status(self.ws, run_id)["status"], "ready_for_review")
        o.record_review(self.ws, run_id, {"verdict": "pass"})
        self.assertEqual(o.status(self.ws, run_id)["status"], "delivered")
        with self.assertRaisesRegex(o.OrchestrationError, "completed delivery"):
            o.abandon(self.ws, run_id, reason="mistake", confirm_stopped=True)
        self.assertEqual(o.status(self.ws, run_id)["status"], "delivered")

    def test_abandon_with_no_non_terminal_tickets_is_a_noop(self) -> None:
        run = self.create([{"ticket_id": "one", "role": "code", "goal": "one", "write_files": ["shared.txt"]}])
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "one")
        o.record_result(self.ws, run_id, "one", {
            "status": "failed", "checks": [{"command": "focused", "status": "fail"}],
        })
        self.assertEqual(o.status(self.ws, run_id)["status"], "blocked")
        result = o.abandon(self.ws, run_id, reason="nothing left", confirm_stopped=True)
        self.assertFalse(result["changed"])
        self.assertEqual(result["tickets"], [])
        self.assertEqual(o.status(self.ws, run_id)["status"], "blocked")

    def test_abandon_pending_same_file_keeps_other_active_lock(self) -> None:
        run = self.create()
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "first")
        owner = o._owner_path(self.ws, "shared.txt")
        self.assertTrue(owner.exists())
        o.abandon(self.ws, run_id, "second", reason="cancel pending", confirm_stopped=True)
        state = o.status(self.ws, run_id)
        self.assertEqual(state["active_locks"], ["shared.txt"])
        self.assertEqual(state["counts"], {"active": 1, "abandoned": 1})
        self.assertTrue(owner.exists(), "another ticket's owner file must stay")
        locks = o.list_locks(self.ws, run_id)
        self.assertEqual(locks["count"], 1)
        self.assertEqual(locks["locks"][0]["ticket_id"], "first")
        self.assertIn("record active results", state["next_action"])
        # The live worker can still record its result normally.
        (self.ws / "shared.txt").write_text("first done\n", encoding="utf-8")
        self.complete(run_id, "first", "done")
        self.assertEqual(o.list_locks(self.ws)["count"], 0)

    def test_clear_locks_refuses_active_worker_and_never_changes_status(self) -> None:
        run = self.create()
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "first")
        with self.assertRaisesRegex(o.OrchestrationError, "--confirm-stopped"):
            o.clear_locks(self.ws, run_id)
        # Simulate a stopped/crashed worker whose ticket no longer runs but whose
        # owner file is stale. `clear_locks` may remove the lock, not the run.
        document = o._load_run(self.ws, run_id)
        document["tickets"][0]["status"] = "unresolved"
        o._save_run(self.ws, document)
        before = o.status(self.ws, run_id)
        cleared = o.clear_locks(self.ws, run_id)
        self.assertEqual(cleared["cleared"], ["shared.txt"])
        self.assertEqual(o.list_locks(self.ws, run_id)["count"], 0)
        after = o.status(self.ws, run_id)
        self.assertEqual(after["active_locks"], [])
        self.assertEqual(after["status"], before["status"], "clear_locks must not change run status")
        self.assertEqual(after["counts"]["unresolved"], 1)
        self.assertEqual(o._load_run(self.ws, run_id)["tickets"][0]["status"], "unresolved")

    def test_locks_clear_cli_requires_run_and_reports_no_traceback(self) -> None:
        run = self.create()
        run_id = run["run_id"]
        o.acquire(self.ws, run_id, "first")
        document = o._load_run(self.ws, run_id)
        document["tickets"][0]["status"] = "unresolved"
        o._save_run(self.ws, document)
        missing = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "orchestration", "locks",
             "--host", "kimi", "--workspace", str(self.ws), "--clear"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)
        self.assertIn("--run", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)
        cleared = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "orchestration", "locks",
             "--host", "kimi", "--workspace", str(self.ws), "--clear", "--run", run_id],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        self.assertEqual(cleared.returncode, 0, cleared.stdout + cleared.stderr)
        payload = json.loads(cleared.stdout)
        self.assertEqual(payload["cleared"], ["shared.txt"])
        self.assertEqual(payload["status"]["status"], "active")
        self.assertEqual(payload["status"]["counts"]["unresolved"], 1)

    def test_triage_single_delegate_and_current_session_fallback(self) -> None:
        fallback = o.triage_task(self.ws, {
            "goal": "analyze one difficult problem",
            "execution_class": "complex",
            "requested_model": "kimi-code/k3.1-pro",
            "current_model": "kimi-code/kimi-for-coding",
            "available_models": [],
        })
        self.assertEqual(fallback["execution_path"], "direct")
        self.assertEqual(fallback["effective_model"], "kimi-code/kimi-for-coding")
        self.assertEqual(fallback["route_source"], "current_session")
        self.assertEqual(fallback["fallback_reason"], "requested_route_unconfigured")
        self.assertFalse(fallback["use_delegate"])
        routed = o.triage_task(self.ws, {
            "goal": "analyze one difficult problem",
            "requested_model": "kimi-code/k3.1-pro",
            "current_model": "kimi-code/kimi-for-coding",
            "available_models": ["kimi-code/k3.1-pro"],
        })
        self.assertEqual(routed["execution_path"], "single_delegate")
        self.assertEqual(routed["execution_class"], "complex")
        self.assertEqual(routed["effective_model"], "kimi-code/k3.1-pro")
        self.assertEqual(routed["route_source"], "secondary_model_pool")
        self.assertEqual(routed["model_route"]["model"], "kimi-code/k3.1-pro")
        run = o.triage_task(self.ws, {
            "goal": "two independent changes", "separable": True,
            "tickets": [{"ticket_id": "a"}, {"ticket_id": "b"}],
        })
        self.assertEqual(run["execution_path"], "run")
        self.assertEqual(run["ticket_count"], 2)
        direct = o.triage_task(self.ws, {"goal": "one focused change"})
        self.assertEqual(direct["execution_path"], "direct")

    def test_triage_records_audit_and_rejects_unavailable_requested_alias(self) -> None:
        spec = self.ws / "triage.json"
        spec.write_text(json.dumps({
            "goal": "single isolated analysis", "requested_model": "strong",
            "requires_isolation": True, "available_models": [],
        }), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "orchestration", "triage",
             "--host", "kimi", "--workspace", str(self.ws), "--spec", str(spec)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["execution_path"], "single_delegate")
        self.assertEqual(payload["effective_model"], "current-session")
        self.assertTrue(Path(payload["path"]).is_file())
        with self.assertRaisesRegex(o.OrchestrationError, "not in the secondary_model pool"):
            o.triage_task(self.ws, {
                "goal": "explicit model", "requested_model": "strong", "available_models": ["other"],
            })

    def test_off_mode_blocks_run_triage_and_init(self) -> None:
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({"agentOrchestrationMode": "off"}), encoding="utf-8")
        result = o.triage_task(self.ws, {
            "goal": "two otherwise separable changes", "separable": True,
            "tickets": [{"ticket_id": "a"}, {"ticket_id": "b"}],
        })
        self.assertEqual(result["execution_path"], "direct")
        self.assertEqual(result["fallback_reason"], "orchestration_off")
        self.assertFalse(result["use_delegate"])
        with self.assertRaisesRegex(o.OrchestrationError, "agentOrchestrationMode is off"):
            self.create()

    def test_design_signals_require_reference_without_size_classifier(self) -> None:
        direct = o.triage_task(self.ws, {"goal": "localized validation fix"})
        self.assertEqual(direct["required_references"], [])
        designed = o.triage_task(self.ws, {
            "goal": "change public state transitions", "design_signals": ["public-contract", "state-machine"],
        })
        self.assertEqual(designed["required_references"], [o.DESIGN_REFERENCE])
        with self.assertRaisesRegex(o.OrchestrationError, "unknown design signals"):
            o.triage_task(self.ws, {"goal": "bad signal", "design_signals": ["large-file"]})
        run = self.create([{
            "ticket_id": "contract", "role": "code", "goal": "preserve public contract",
            "write_files": ["shared.txt"], "design_signals": ["public-contract"],
        }])
        ticket = o._load_run(self.ws, run["run_id"])["tickets"][0]
        self.assertEqual(ticket["required_references"], [o.DESIGN_REFERENCE])

    def test_default_worker_route_and_complex_escalation(self) -> None:
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationRoles": {
                "lead": {"provider": "", "model": "pm-default", "effort": "high", "skill": ""},
                "code": {"provider": "", "model": "code-default", "effort": "low", "skill": "programmer-code-editor"},
                "docs": {"provider": "", "model": "docs-default", "effort": "low", "skill": "programmer-docs-editor"},
                "reviewer": {"provider": "", "model": "review-default", "effort": "high", "skill": ""},
                "escalation": {"provider": "", "model": "strong-default", "effort": "max", "skill": ""},
            }
        }), encoding="utf-8")
        run = self.create([
            {"ticket_id": "routine", "role": "code", "goal": "routine", "write_files": ["shared.txt"]},
            {"ticket_id": "hard", "role": "code", "goal": "hard", "write_files": ["other.txt"], "difficulty": "complex"},
        ])
        self.assertEqual(run["lead_route"], {})
        loaded = o._load_run(self.ws, run["run_id"])
        self.assertEqual(loaded["tickets"][0]["model_route"]["model"], "code-default")
        self.assertEqual(loaded["tickets"][1]["model_route"]["model"], "strong-default")
        self.assertEqual(o.role_route(self.ws, "code", "complex")["selected_role"], "complex")
        self.assertEqual(o.role_route(self.ws, "code", "complex")["execution_class"], "complex")
        self.assertEqual(o.role_route(self.ws, "code", "complex")["specialization"], "code")
        complex_run = o.create_run(self.ws, {
            "goal": "run-level difficulty", "difficulty": "complex",
            "tickets": [{"ticket_id": "inherited", "role": "code", "goal": "hard", "write_files": ["third.txt"]}],
        })
        inherited = o._load_run(self.ws, complex_run["run_id"])["tickets"][0]
        self.assertEqual(inherited["difficulty"], "complex")
        self.assertEqual(inherited["model_route"]["model"], "strong-default")

    def test_role_routes_and_expert_files(self) -> None:
        route = o.role_route(self.ws, "code")
        self.assertEqual(route["skill"], "programmer-code-editor")
        self.assertEqual(route["execution_class"], "routine")
        prototype = o.role_route(self.ws, "prototype")
        self.assertEqual(prototype["skill"], "programmer-prototype-designer")
        reviewer = o.role_route(self.ws, "reviewer")
        self.assertEqual(reviewer["skill"], "programmer-reviewer")
        self.assertEqual(reviewer["execution_class"], "complex")
        config_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationRoles": {"code": {"provider": "p", "model": "", "effort": "", "skill": "programmer-code-editor"}}
        }), encoding="utf-8")
        with self.assertRaises(o.OrchestrationError):
            o.role_route(self.ws, "code")
        for name in ("programmer-code-editor", "programmer-docs-editor", "programmer-prototype-designer", "programmer-reviewer", "programmer-leader"):
            self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file())
        for name in ("leader", "executor", "complex-executor"):
            text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
            self.assertNotRegex(text.split("---", 2)[1], r"(?m)^model:")

    def test_lead_route_is_ignored_but_worker_route_stays_strict(self) -> None:
        config_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationRoles": {"lead": {"provider": "pref-provider", "model": "lead-model", "effort": "high", "skill": ""}}
        }), encoding="utf-8")
        run = self.create()
        state = o.status(self.ws, run["run_id"])
        self.assertEqual(state["lead_route"], {})
        self.assertEqual(state["lead_route_warnings"], [])
        (config_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationRoles": {
                "lead": {"provider": "", "model": "lead-model", "effort": "", "skill": ""},
                "code": {"provider": "p", "model": "", "effort": "", "skill": "programmer-code-editor"},
            }
        }), encoding="utf-8")
        with self.assertRaisesRegex(o.OrchestrationError, "provider requires a model"):
            self.create([{"ticket_id": "code", "role": "code", "goal": "code", "write_files": ["shared.txt"]}])
        os.environ["PROGRAMMER_WORKFLOW_HOST"] = "dsh"
        (config_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationRoles": {"lead": {"provider": "pref-provider", "model": "lead-model", "effort": "", "skill": ""}}
        }), encoding="utf-8")
        run = self.create([{"ticket_id": "dsh-ticket", "role": "code", "goal": "dsh", "write_files": ["other.txt"]}])
        state = o.status(self.ws, run["run_id"])
        self.assertEqual(state["lead_route"], {})
        self.assertEqual(state["lead_route_warnings"], [])


if __name__ == "__main__":
    unittest.main()
