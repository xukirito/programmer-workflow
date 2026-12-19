from __future__ import annotations

import json
import os
import runpy
import shutil
import subprocess
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
SCRIPTS = ROOT / "skills" / "programmer-workflow" / "scripts"
import sys
sys.path.insert(0, str(SCRIPTS))

from lib import office  # noqa: E402

PARTS = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml", "pptx": "ppt/presentation.xml"}


def make_package(path: Path, kind: str, text: str = "original", macro: bytes | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(PARTS[kind], f"<document><text>{text}</text></document>")
        if macro is not None:
            archive.writestr("xl/vbaProject.bin", macro)


def replace_text(path: Path, old: str, new: str) -> None:
    with zipfile.ZipFile(path) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    changed = False
    for name, data in list(entries.items()):
        if name.endswith(".xml") and old.encode() in data:
            entries[name] = data.replace(old.encode(), new.encode())
            changed = True
    if not changed:
        raise AssertionError(f"text not found in {path}: {old}")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in entries.items():
            target.writestr(name, data)


def text_of(path: Path, kind: str = "docx") -> str:
    with zipfile.ZipFile(path) as archive:
        return archive.read(PARTS[kind]).decode("utf-8")


class OfficeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TEST_TMP / ("office-" + uuid.uuid4().hex)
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

    def begin(self, source: Path) -> dict:
        return office.begin_office(self.ws, {"source": str(source)})

    def finish(self, state: dict, backend: str = "local-anthropic") -> dict:
        return office.finish_office(self.ws, state["document_id"], {
            "backend": backend,
            "verification": {"content": True, "structure": True, "visual": "not_run", "formula": "not_applicable"},
        })

    def test_all_formats_first_and_second_update_same_A(self) -> None:
        for kind in PARTS:
            with self.subTest(kind=kind):
                source = self.ws / f"{kind}-source.{kind}"
                make_package(source, kind)
                first = self.begin(source)
                work = self.ws / first["operation"]["work"]
                replace_text(work, "original", "first")
                done = self.finish(first)
                output = self.ws / done["current_output"]
                self.assertEqual(done["revision"], 1)
                self.assertTrue((self.ws / first["operation"]["baseline_backup"]).is_file())
                self.assertIn("original", text_of(source, kind))
                self.assertIn("original", text_of(source, kind))
                self.assertIn("first", text_of(output, kind))
                second = office.begin_office(self.ws, {"document": done["document_id"]})
                self.assertEqual(second["operation"]["base_path"], done["current_output"])
                replace_text(self.ws / second["operation"]["work"], "first", "second")
                done2 = self.finish(second)
                self.assertEqual(done2["revision"], 2)
                self.assertEqual(done2["current_output"], done["current_output"])
                self.assertIn("second", text_of(output, kind))
                visible = list(output.parent.glob("output*"))
                self.assertEqual(visible, [output])

    def test_user_edit_between_tasks_is_new_base(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        first = self.begin(source)
        replace_text(self.ws / first["operation"]["work"], "original", "agent")
        done = self.finish(first)
        output = self.ws / done["current_output"]
        replace_text(output, "agent", "user")
        second = office.begin_office(self.ws, {"document": done["document_id"]})
        self.assertIn("user", text_of(self.ws / second["operation"]["work"]))
        replace_text(self.ws / second["operation"]["work"], "user", "user+agent")
        self.finish(second)
        self.assertIn("user+agent", text_of(output))

    def test_mid_operation_drift_never_overwrites_and_abort_preserves_work(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        first = self.begin(source)
        replace_text(self.ws / first["operation"]["work"], "original", "first")
        done = self.finish(first)
        output = self.ws / done["current_output"]
        second = office.begin_office(self.ws, {"document": done["document_id"]})
        work = self.ws / second["operation"]["work"]
        replace_text(work, "first", "stale-agent")
        replace_text(output, "first", "concurrent-user")
        with self.assertRaisesRegex(ValueError, "changed during Office operation"):
            self.finish(second)
        self.assertIn("concurrent-user", text_of(output))
        aborted = office.abort_office(self.ws, done["document_id"])
        self.assertIsNone(aborted["operation"])
        self.assertTrue((self.ws / aborted["last_rejected_work"]).is_file())
        self.assertIn("concurrent-user", text_of(output))

    def test_explicit_new_version_switches_current_without_changing_old_A(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        first = self.begin(source)
        replace_text(self.ws / first["operation"]["work"], "original", "A")
        done = self.finish(first)
        old_A = self.ws / done["current_output"]
        new_path = self.ws / "explicit-new.docx"
        second = office.begin_office(self.ws, {"document": done["document_id"], "new_version": True, "output": str(new_path)})
        replace_text(self.ws / second["operation"]["work"], "A", "B")
        done2 = self.finish(second)
        self.assertEqual(done2["current_output"], "explicit-new.docx")
        self.assertIn("A", text_of(old_A))
        self.assertIn("B", text_of(new_path))

    def test_corrupt_work_never_replaces_source_or_output(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        state = self.begin(source)
        work = self.ws / state["operation"]["work"]
        work.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ValueError, "valid OOXML"):
            self.finish(state)
        self.assertFalse((self.ws / state["operation"]["output"]).exists())
        self.assertIn("original", text_of(source))
        office.abort_office(self.ws, state["document_id"])

    def test_continuation_cannot_change_path_without_new_version(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        first = self.begin(source)
        replace_text(self.ws / first["operation"]["work"], "original", "A")
        done = self.finish(first)
        with self.assertRaisesRegex(ValueError, "requires explicit new_version"):
            office.begin_office(self.ws, {"document": done["document_id"], "output": "other.docx"})
        self.assertIn("A", text_of(self.ws / done["current_output"]))

    def test_finish_rechecks_base_after_backup(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        first = self.begin(source)
        replace_text(self.ws / first["operation"]["work"], "original", "first")
        done = self.finish(first)
        output = self.ws / done["current_output"]
        second = office.begin_office(self.ws, {"document": done["document_id"]})
        replace_text(self.ws / second["operation"]["work"], "first", "stale")
        original_copy = office.shutil.copy2
        def modify_after_backup(src, dst):
            original_copy(src, dst)
            replace_text(output, "first", "internal-user")
        with mock.patch.object(office.shutil, "copy2", side_effect=modify_after_backup):
            with self.assertRaisesRegex(ValueError, "changed during finish"):
                self.finish(second)
        self.assertIn("internal-user", text_of(output))
        office.abort_office(self.ws, done["document_id"])

    def test_new_macro_part_is_rejected(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        state = self.begin(source)
        work = self.ws / state["operation"]["work"]
        with zipfile.ZipFile(work, "a") as archive:
            archive.writestr("word/vbaProject.bin", b"injected")
        with self.assertRaisesRegex(ValueError, "VBA/macro"):
            self.finish(state)
        self.assertFalse((self.ws / state["operation"]["output"]).exists())

    def test_output_extension_must_match_format(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        with self.assertRaisesRegex(ValueError, "extension must match"):
            office.begin_office(self.ws, {"source": str(source), "output": "wrong.xlsx"})
        self.assertFalse((self.ws / "wrong.xlsx").exists())

    def test_finish_rejects_unknown_verification_level(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        state = self.begin(source)
        replace_text(self.ws / state["operation"]["work"], "original", "first")
        with self.assertRaisesRegex(ValueError, "visual verification must be"):
            office.finish_office(self.ws, state["document_id"], {
                "backend": "local-anthropic",
                "verification": {"content": True, "structure": True, "visual": "FAILED"},
            })
        self.assertFalse((self.ws / state["operation"]["output"]).exists())
        office.abort_office(self.ws, state["document_id"])

    def test_macro_part_cannot_disappear(self) -> None:
        source = self.ws / "source.xlsm"
        make_package(source, "xlsx", macro=b"VBA")
        state = self.begin(source)
        work = self.ws / state["operation"]["work"]
        with zipfile.ZipFile(work) as archive:
            entries = {name: data for name, data in ((n, archive.read(n)) for n in archive.namelist()) if name != "xl/vbaProject.bin"}
        with zipfile.ZipFile(work, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)
        with self.assertRaisesRegex(ValueError, "VBA/macro"):
            self.finish(state)
        self.assertFalse((self.ws / state["operation"]["output"]).exists())

    def test_cli_begin_finish_status_end_to_end(self) -> None:
        source = self.ws / "source.docx"
        make_package(source, "docx")
        begin_spec = self.ws / "begin.json"
        begin_spec.write_text(json.dumps({"source": "source.docx"}), encoding="utf-8")
        begin = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "office", "begin", "--host", "kimi",
             "--workspace", str(self.ws), "--spec", str(begin_spec)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, env=dict(os.environ),
        )
        self.assertEqual(begin.returncode, 0, begin.stdout + begin.stderr)
        state = json.loads(begin.stdout)
        replace_text(self.ws / state["operation"]["work"], "original", "cli")
        finish_spec = self.ws / "finish.json"
        finish_spec.write_text(json.dumps({
            "backend": "local-anthropic",
            "verification": {"content": True, "structure": True, "visual": "not_run", "formula": "not_applicable"},
        }), encoding="utf-8")
        finish = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "office", "finish", "--host", "kimi",
             "--workspace", str(self.ws), "--document", state["document_id"], "--spec", str(finish_spec)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, env=dict(os.environ),
        )
        self.assertEqual(finish.returncode, 0, finish.stdout + finish.stderr)
        status = subprocess.run(
            [sys.executable, str(SCRIPTS / "companion.py"), "office", "status", "--host", "kimi",
             "--workspace", str(self.ws), "--document", state["document_id"]],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, env=dict(os.environ),
        )
        self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
        payload = json.loads(status.stdout)
        self.assertTrue(payload["output_exists"])
        self.assertEqual(payload["revision"], 1)
        self.assertIn("cli", text_of(self.ws / payload["current_output"]))

    def test_packed_script_guards_are_present_in_source(self) -> None:
        formats = ROOT / "skills" / "programmer-docs-editor" / "formats"
        for script in (
            formats / "docx" / "scripts" / "merge_runs.py",
            formats / "docx" / "scripts" / "comment.py",
            formats / "pptx" / "scripts" / "add_slide.py",
        ):
            text = script.read_text(encoding="utf-8")
            self.assertIn("refusing to overwrite", text)
            self.assertIn("if not args.output", text)
            if script.name == "add_slide.py":
                self.assertIn("if output is None", text)
        for kind in PARTS:
            validator = (formats / kind / "scripts" / "office" / "validate.py").read_text(encoding="utf-8")
            self.assertIn("--auto-repair on packed input requires --output", validator)
            self.assertIn("rezip(unpacked_dir, repair_target)", validator)

    @unittest.skipIf(sys.version_info < (3, 10), "Anthropic Office scripts require Python 3.10+")
    def test_packed_scripts_refuse_implicit_in_place_overwrite(self) -> None:
        formats = ROOT / "skills" / "programmer-docs-editor" / "formats"
        fake_minidom = mock.MagicMock()
        fake_common = mock.MagicMock()
        fake_common.DefusedXmlException = Exception
        fake_modules = {
            "defusedxml": mock.MagicMock(),
            "defusedxml.minidom": fake_minidom,
            "defusedxml.common": fake_common,
        }
        cases = []
        for name in ("source.docx", "source.pptx"):
            kind = name.split(".")[1]
            source = self.ws / name
            make_package(source, kind)
            cases.append((formats / kind / "scripts" / ("add_slide.py" if kind == "pptx" else "merge_runs.py"), source, ["slide1.xml"] if kind == "pptx" else []))
        cases.append((formats / "docx" / "scripts" / "comment.py", self.ws / "source.docx", ["comment"]))
        for script, source, extra in cases:
            before = source.read_bytes()
            script_dir = str(script.parent)
            sys.path.insert(0, script_dir)
            try:
                with mock.patch.dict(sys.modules, fake_modules), mock.patch.object(sys, "argv", [str(script), str(source), *extra]):
                    namespace = runpy.run_path(str(script))
                    with self.assertRaises(SystemExit) as caught:
                        namespace["main"]()
                self.assertNotEqual(caught.exception.code, 0)
                self.assertEqual(source.read_bytes(), before)
                if source.suffix == ".pptx":
                    with self.assertRaisesRegex(ValueError, "output is required"):
                        namespace["add_slide_to_package"](source, "slide1.xml")
            finally:
                sys.path.remove(script_dir)
        class DummyValidator:
            def __init__(self, *args, **kwargs): pass
            def repair(self): return 0
            def validate(self): return True
        fake_validators = mock.MagicMock()
        fake_validators.DOCXSchemaValidator = DummyValidator
        fake_validators.PPTXSchemaValidator = DummyValidator
        fake_validators.RedliningValidator = DummyValidator
        fake_modules["defusedxml.ElementTree"] = mock.MagicMock()
        fake_modules["validators"] = fake_validators
        for kind in PARTS:
            source = self.ws / f"validator-{kind}.{kind}"
            make_package(source, kind)
            validator = formats / kind / "scripts" / "office" / "validate.py"
            script_dir = str(validator.parent)
            sys.path.insert(0, script_dir)
            try:
                with mock.patch.dict(sys.modules, fake_modules):
                    wrong_suffix = self.ws / ("wrong.pptx" if kind == "docx" else "wrong.docx")
                    for argv in (
                        [str(validator), str(source), "--auto-repair"],
                        [str(validator), str(source), "--auto-repair", "--output", str(wrong_suffix)],
                    ):
                        before = source.read_bytes()
                        with mock.patch.object(sys, "argv", argv):
                            namespace = runpy.run_path(str(validator))
                            with self.assertRaises(SystemExit) as caught:
                                namespace["main"]()
                        self.assertNotEqual(caught.exception.code, 0)
                        self.assertEqual(source.read_bytes(), before)
                    before = source.read_bytes()
                    with mock.patch.object(sys, "argv", [str(validator), str(source)]):
                        namespace = runpy.run_path(str(validator))
                        with self.assertRaises(SystemExit) as caught:
                            namespace["main"]()
                    self.assertEqual(caught.exception.code, 0)
                    self.assertEqual(source.read_bytes(), before)
            finally:
                sys.path.remove(script_dir)
            text = validator.read_text(encoding="utf-8")
            self.assertIn("--auto-repair on packed input requires --output", text)
            self.assertIn("rezip(unpacked_dir, repair_target)", text)

    def test_doctor_prepare_and_third_party_notices(self) -> None:
        doctor = office.office_doctor(self.ws)
        self.assertTrue(doctor["core_runtime_unchanged"])
        site = self.ws / ".programmer-workflow" / "office" / "runtime" / "python" / "Lib" / "site-packages"
        (site / "openpyxl").mkdir(parents=True)
        node_pkg = self.ws / ".programmer-workflow" / "office" / "runtime" / "node" / "node_modules" / "docx"
        node_pkg.mkdir(parents=True)
        isolated = office.office_doctor(self.ws)
        self.assertTrue(isolated["python_packages"]["openpyxl"])
        self.assertTrue(isolated["node_packages"]["docx"])
        plan = office.prepare_office(self.ws)
        self.assertTrue(plan["dry_run"])
        self.assertFalse(plan["network_or_install_executed"])
        self.assertTrue(any("venv" in command for command in plan["commands"]))
        for kind in PARTS:
            root = ROOT / "skills" / "programmer-docs-editor" / "formats" / kind
            self.assertTrue((root / "SKILL.md").is_file())
            self.assertTrue((root / "LICENSE.txt").is_file())
            text = (root / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn("npm install` first", text)
        self.assertIn("c82f95bc9d46711013adb11f692bcd915f559ce0", (ROOT / "skills" / "programmer-docs-editor" / "NOTICE.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
