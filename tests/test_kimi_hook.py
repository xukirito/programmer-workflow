from __future__ import annotations

import importlib.util
import io
import json
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
HOOK_PATH = ROOT / "scripts" / "kimi_settings_hook.py"
SPEC = importlib.util.spec_from_file_location("kimi_settings_hook", HOOK_PATH)
assert SPEC is not None and SPEC.loader is not None
hook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hook)


class KimiSettingsHookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workspace = TEST_TMP / ("hook-" + uuid.uuid4().hex)
        self.workspace.mkdir()

    def tearDown(self) -> None:
        import shutil
        shutil.rmtree(self.workspace, ignore_errors=True)

    def test_existing_server_is_reused_without_spawning(self) -> None:
        with mock.patch.object(hook, "_read_payload", return_value={}), \
             mock.patch.object(hook, "_server_ready", return_value=True), \
             mock.patch.object(hook.subprocess, "Popen") as popen:
            self.assertEqual(hook.main(), 0)
        popen.assert_not_called()

    def test_hook_payload_workspace_is_passed_to_detached_server(self) -> None:
        payload = {"hook_event_name": "SessionStart", "cwd": str(self.workspace)}
        with mock.patch.object(hook, "_read_payload", return_value=payload), \
             mock.patch.object(hook, "_server_ready", side_effect=[False, True]), \
             mock.patch.object(hook.subprocess, "Popen") as popen:
            self.assertEqual(hook.main(), 0)
        command = popen.call_args[0][0]
        kwargs = popen.call_args[1]
        self.assertEqual(command[command.index("--workspace") + 1], str(self.workspace.resolve()))
        self.assertEqual(kwargs["cwd"], str(self.workspace.resolve()))
        self.assertEqual(kwargs["stdout"], hook.subprocess.DEVNULL)
        self.assertNotIn("--open", command)

    def test_stale_fixed_port_falls_back_to_discovered_random_server(self) -> None:
        with mock.patch.object(hook, "_read_payload", return_value={"cwd": str(self.workspace)}), \
             mock.patch.object(hook, "_server_ready", return_value=False), \
             mock.patch.object(hook, "_discover_server", side_effect=[None, 9123]), \
             mock.patch.object(hook, "_spawn") as spawn, \
             mock.patch.object(hook.time, "sleep", return_value=None):
            self.assertEqual(hook.main(), 0)
        self.assertEqual(spawn.call_count, 2)
        self.assertEqual(spawn.call_args_list[0][0][2], hook.PORT)
        self.assertEqual(spawn.call_args_list[1][0][2], 0)

    def test_health_rejects_older_settings_api(self) -> None:
        class FakeResponse:
            status = 200
            def read(self):
                return json.dumps({
                    "ok": True, "application": "programmer-workflow", "apiVersion": 1,
                    "host": "kimi", "configRootHash": "root",
                }).encode("utf-8")
        class FakeConnection:
            def __init__(self, *args, **kwargs): pass
            def request(self, *args): pass
            def getresponse(self): return FakeResponse()
            def close(self): pass
        with mock.patch.object(hook.http.client, "HTTPConnection", FakeConnection), \
             mock.patch.object(hook, "_root_hash", return_value="root"):
            self.assertIsNone(hook._health(hook.PORT))

    def test_health_rejects_stale_config_schema(self) -> None:
        class FakeResponse:
            status = 200
            def read(self):
                return json.dumps({
                    "ok": True, "application": "programmer-workflow", "apiVersion": 2,
                    "host": "kimi", "configRootHash": "root", "configSchema": "old-schema",
                }).encode("utf-8")
        class FakeConnection:
            def __init__(self, *args, **kwargs): pass
            def request(self, *args): pass
            def getresponse(self): return FakeResponse()
            def close(self): pass
        with mock.patch.object(hook.http.client, "HTTPConnection", FakeConnection), \
             mock.patch.object(hook, "_root_hash", return_value="root"), \
             mock.patch.object(hook, "_schema_fingerprint", return_value="new-schema"):
            self.assertIsNone(hook._health(hook.PORT))

    def test_payload_parser_ignores_invalid_input(self) -> None:
        with mock.patch.object(hook.sys, "stdin", io.StringIO("not-json")):
            self.assertEqual(hook._read_payload(), {})
        with mock.patch.object(hook.sys, "stdin", io.StringIO(json.dumps({"cwd": "ok"}))):
            self.assertEqual(hook._read_payload(), {"cwd": "ok"})


if __name__ == "__main__":
    unittest.main()
