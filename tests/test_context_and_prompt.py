from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib import context as contextlib_project  # noqa: E402
from lib import memory_nudge  # noqa: E402
from lib import prompt_coach  # noqa: E402
from lib.memory import MemoryStore, boot_payload, boot_text, budgeted_memory_entries  # noqa: E402

HOOK_PATH = ROOT / "scripts" / "kimi_prompt_hook.py"
SPEC = importlib.util.spec_from_file_location("kimi_prompt_hook", HOOK_PATH)
assert SPEC and SPEC.loader
hook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hook)


class ContextPromptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TEST_TMP / ("context-" + uuid.uuid4().hex)
        self.ws = self.tmp / "workspace"
        self.ws.mkdir(parents=True)
        self.old = {key: os.environ.get(key) for key in ("PROGRAMMER_WORKFLOW_HOST", "PROGRAMMER_WORKFLOW_GLOBAL", "PROGRAMMER_WORKFLOW_HOME")}
        os.environ["PROGRAMMER_WORKFLOW_HOST"] = "kimi"
        os.environ["PROGRAMMER_WORKFLOW_GLOBAL"] = str(self.tmp / "global")
        os.environ["PROGRAMMER_WORKFLOW_HOME"] = str(self.tmp / "memory")
        (self.ws / "a.py").write_text("print('a')\n", encoding="utf-8")
        (self.ws / "b.py").write_text("print('b')\n", encoding="utf-8")

    def tearDown(self) -> None:
        for key, value in self.old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.tmp, ignore_errors=True)

    def topic(self, topic_id, evidence):
        return {
            "id": topic_id,
            "kind": "integration" if topic_id.startswith("integration") else "architecture",
            "title": topic_id,
            "summary": "short handoff " + topic_id,
            "body": "Detailed body must not be injected at boot.",
            "evidence": [evidence],
            "confidence": "high",
        }

    def test_context_index_stale_and_incremental_affected(self) -> None:
        contextlib_project.initialize(self.ws)
        contextlib_project.upsert(self.ws, self.topic("architecture-main", "a.py"))
        contextlib_project.upsert(self.ws, self.topic("integration-device", "b.py"))
        boot = contextlib_project.boot(self.ws, 2500)
        self.assertIn("architecture-main", boot["text"])
        self.assertNotIn("Detailed body", boot["text"])
        affected = contextlib_project.affected(self.ws, ["a.py"])
        self.assertEqual([item["id"] for item in affected["affected"]], ["architecture-main"])
        self.assertEqual(affected["unchanged_count"], 1)
        unchanged = contextlib_project.check(self.ws)
        self.assertGreaterEqual(unchanged["metadata_hits"], 1)
        (self.ws / "a.py").write_text("print('changed')\n", encoding="utf-8")
        checked = contextlib_project.check(self.ws)
        self.assertEqual([item["id"] for item in checked["stale"]], ["architecture-main"])
        self.assertGreaterEqual(checked["hashed_files"], 1)
        self.assertIn("STALE TOPICS", contextlib_project.boot(self.ws, 2500)["text"])
        (self.ws / "b.py").unlink()
        checked = contextlib_project.check(self.ws)
        integration = next(item for item in checked["stale"] if item["id"] == "integration-device")
        self.assertEqual(integration["missing_evidence"], ["b.py"])

    def test_context_rejects_missing_evidence(self) -> None:
        with self.assertRaisesRegex(contextlib_project.ContextError, "does not exist"):
            contextlib_project.upsert(self.ws, self.topic("missing", "missing.py"))

    def test_context_rejects_secrets_and_bad_paths_without_overwrite(self) -> None:
        contextlib_project.upsert(self.ws, self.topic("architecture-main", "a.py"))
        before = (contextlib_project.context_root(self.ws) / "manifest.json").read_text(encoding="utf-8")
        bad = self.topic("architecture-main", "a.py")
        bad["summary"] = "token=abcdefghijklmnop"
        with self.assertRaises(contextlib_project.ContextError):
            contextlib_project.upsert(self.ws, bad)
        with self.assertRaises(contextlib_project.ContextError):
            contextlib_project.upsert(self.ws, self.topic("escape", "../outside"))
        self.assertEqual((contextlib_project.context_root(self.ws) / "manifest.json").read_text(encoding="utf-8"), before)

    def test_memory_budget_core_first_and_compact_audit(self) -> None:
        core = {"id": "core", "text": "c" * 300, "detail": "", "tags": ["core"]}
        other = {"id": "other", "text": "o" * 300, "detail": "", "tags": []}
        selected = budgeted_memory_entries([], [other, core], 350)
        self.assertEqual([item["id"] for item in selected["workspace"]], ["core"])
        self.assertEqual(selected["omitted"], 1)
        store = MemoryStore("workspace", workspace=self.ws)
        store.ensure()
        target, _ = store.add(kind="convention", text="use the existing test command", status="active")
        source, _ = store.add(kind="convention", text="use the existing test command", status="active", dedupe=False)
        proposed, _ = store.add(kind="habit", text="candidate remains proposed", status="proposed")
        self.assertTrue(store.audit()["duplicates"])
        store.compact(target["id"], [source["id"]], text="Use the existing focused test command.")
        self.assertEqual(store.entries(status="archived")[0]["id"], source["id"])
        self.assertEqual(store.entries(status="proposed")[0]["id"], proposed["id"])
        self.assertEqual(len(store.entries(status="active")), 1)

    def test_boot_exposes_orchestration_and_context_policies(self) -> None:
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationMode": "off",
            "agentOrchestrationMaxWorkers": 2,
            "projectContextAutoUpdate": False,
            "agentOrchestrationRoles": {
                "lead": {"provider": "pref", "model": "", "effort": "", "skill": ""},
            },
        }), encoding="utf-8")
        payload = boot_payload(self.ws)
        self.assertEqual(payload["orchestration"]["mode"], "off")
        self.assertEqual(payload["orchestration"]["maxWorkers"], 2)
        self.assertFalse(payload["project_context"]["autoUpdate"])
        self.assertTrue(payload["orchestration"]["leadUsesHostModel"])
        self.assertEqual(payload["orchestration"]["warnings"], [])
        text = boot_text(self.ws)
        self.assertIn("orchestration is off: for complex or separable work", text)
        self.assertIn("pros/cons", text)
        (global_dir / "config.json").write_text(json.dumps({
            "agentOrchestrationMode": "adaptive",
            "agentOrchestrationMaxWorkers": 2,
            "projectContextAutoUpdate": False,
        }), encoding="utf-8")
        text = boot_text(self.ws)
        self.assertIn("orchestration is adaptive", text)
        self.assertNotIn("orchestration is off:", text)

    def test_orchestration_defaults_to_adaptive(self) -> None:
        payload = boot_payload(self.ws)
        self.assertEqual(payload["orchestration"]["mode"], "adaptive")
        text = boot_text(self.ws)
        self.assertIn("orchestration is adaptive", text)
        self.assertNotIn("orchestration is off:", text)

    def test_prompt_coach_complete_missing_and_bypass(self) -> None:
        complete = """# 目标
修改 src/app.py 的现有校验逻辑。
# 背景与范围
当前项目已有测试，只改该文件，不改公开接口。
# 约束
必须保持原有错误格式和输出质量。
# 验收
运行现有测试并全部通过。
# 输出
给出变更摘要和测试结果。
""" + "补充说明。\n" * 100
        self.assertFalse(prompt_coach.inspect_prompt(complete, 100)["triggered"])
        poor = "请优化一下。" * 100
        result = prompt_coach.inspect_prompt(poor, 100)
        self.assertTrue(result["triggered"])
        self.assertLessEqual(len(result["suggestions"]), 3)
        self.assertIn("按原文继续", prompt_coach.additional_context(result))
        self.assertFalse(prompt_coach.inspect_prompt("按原文继续", 1)["triggered"])
        self.assertFalse(prompt_coach.inspect_prompt("short", 100)["triggered"])

    def test_prompt_coach_nonblocking_risk_and_manual(self) -> None:
        optional = prompt_coach.inspect_prompt("请修改当前项目的配置读取逻辑。" * 50, 100)
        self.assertTrue(optional["triggered"])
        self.assertFalse(optional["blocking"])
        self.assertIn("Do not pause", prompt_coach.additional_context(optional))
        risky = prompt_coach.inspect_prompt("请删除这些文件。" * 50, 100)
        self.assertTrue(risky["blocking"])
        self.assertEqual(risky["kind"], "missing_constraints")
        structured_risky = """# 目标
删除当前仓库中的旧构建文件。
# 背景
当前项目已有多个构建目录。
# 验收
删除后运行测试并确认通过。
# 输出
给出删除清单和测试结果。
""" + "补充说明。\n" * 100
        structured_result = prompt_coach.inspect_prompt(structured_risky, 100)
        self.assertTrue(structured_result["triggered"])
        self.assertTrue(structured_result["blocking"])
        self.assertEqual(structured_result["kind"], "missing_constraints")
        manual = prompt_coach.inspect_prompt("请优化一下。", 50000, manual=True)
        self.assertTrue(manual["triggered"])
        self.assertTrue(manual["blocking"])
        structured = """1. 修改 a.py：保持现有接口并运行单元测试。
2. 修改 b.py：只新增输入校验，保持错误格式。
3. 更新 README：说明当前行为并给出验证命令。
背景：当前仓库已有测试。范围：只改上述文件。约束：不得改变公开契约。
验收：运行现有测试并全部通过。输出：变更摘要和测试结果。
""" + "补充上下文。\n" * 100
        self.assertFalse(prompt_coach.inspect_prompt(structured, 100)["triggered"])

    def test_memory_nudges_are_protocol_only(self) -> None:
        explicit = memory_nudge.inspect_memory_prompt("以后都使用现有测试命令")
        self.assertEqual(explicit["kind"], "explicit_remember")
        self.assertFalse(explicit["prompt_stored"])
        self.assertIn("active only", memory_nudge.additional_context(explicit))
        correction = memory_nudge.inspect_memory_prompt("上次也说过不要再扩大范围")
        self.assertEqual(correction["kind"], "persistent_correction")
        self.assertIn("finish the current task first", memory_nudge.additional_context(correction))
        self.assertFalse(memory_nudge.inspect_memory_prompt("修改这个文件")["triggered"])
        with mock.patch.object(hook.sys, "stdin", io.StringIO(json.dumps({"cwd": str(self.ws), "prompt": "记住这个项目都使用现有测试"}))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(hook.main(), 0)
            self.assertIn("MEMORY NUDGE", out.getvalue())
            self.assertNotIn("记住这个项目", out.getvalue())

    def test_real_subprocess_utf8_stdin_and_hook_stdout(self) -> None:
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({
            "promptCoachEnabled": True, "promptCoachCharThreshold": 100,
        }), encoding="utf-8")
        env = dict(os.environ)
        prompt = "# 目标\n修改 a.py 并保持接口\n# 背景\n已有测试，只改该文件\n# 约束\n必须保持输出质量\n# 验收\n运行测试并全部通过\n# 输出\n给出摘要\n" + "补充说明。\n" * 30
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "prompt-coach", "--host", "dsh", "--workspace", str(self.ws)],
            input=json.dumps({"prompt": prompt}, ensure_ascii=False).encode("utf-8"),
            capture_output=True, env=env, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout.decode("utf-8"))["triggered"])
        poor = "请优化一下。" * 100
        result = subprocess.run(
            [sys.executable, str(HOOK_PATH)],
            input=json.dumps({"cwd": str(self.ws), "prompt": poor}, ensure_ascii=False).encode("utf-8"),
            capture_output=True, env=env, timeout=20,
        )
        text = result.stdout.decode("utf-8")
        self.assertIn("PROMPT COACH", text)
        self.assertNotIn(poor, text)

    def test_kimi_hook_disabled_enabled_and_fail_open(self) -> None:
        prompt = "请优化一下。" * 100
        with mock.patch.object(hook.sys, "stdin", io.StringIO(json.dumps({"cwd": str(self.ws), "prompt": prompt}))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(hook.main(), 0)
            self.assertEqual(out.getvalue(), "")
        global_dir = Path(os.environ["PROGRAMMER_WORKFLOW_GLOBAL"])
        global_dir.mkdir(parents=True, exist_ok=True)
        (global_dir / "config.json").write_text(json.dumps({"promptCoachEnabled": True, "promptCoachCharThreshold": 100}), encoding="utf-8")
        with mock.patch.object(hook.sys, "stdin", io.StringIO(json.dumps({"cwd": str(self.ws), "prompt": prompt}))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(hook.main(), 0)
            self.assertIn("PROMPT COACH", out.getvalue())
            self.assertNotIn(prompt, out.getvalue())
        with mock.patch.object(hook.sys, "stdin", io.StringIO("not-json")):
            self.assertEqual(hook.main(), 0)


if __name__ == "__main__":
    unittest.main()
