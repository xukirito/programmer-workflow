from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_PATH = ROOT / "scripts" / "kimi_open_settings.py"
SPEC = importlib.util.spec_from_file_location("kimi_open_settings", LAUNCHER_PATH)
assert SPEC is not None and SPEC.loader is not None
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)


class SettingsLauncherTests(unittest.TestCase):
    def test_existing_server_opens_quick_link_without_spawning(self) -> None:
        with mock.patch.object(launcher, "server_ready", return_value=True), \
             mock.patch.object(launcher.webbrowser, "open", return_value=True) as open_browser, \
             mock.patch.object(launcher.subprocess, "call") as call:
            self.assertEqual(launcher.main(), 0)
        open_browser.assert_called_once_with(launcher.QUICK_URL)
        call.assert_not_called()

    def test_missing_server_runs_existing_settings_command(self) -> None:
        with mock.patch.object(launcher, "server_ready", return_value=False), \
             mock.patch.object(launcher.hook, "_discover_server", return_value=None), \
             mock.patch.object(launcher.subprocess, "call", return_value=0) as call:
            self.assertEqual(launcher.main(), 0)
        command = call.call_args[0][0]
        self.assertEqual(command[0], launcher.sys.executable)
        self.assertTrue(command[1].endswith("companion.py"))
        self.assertIn("settings", command)
        self.assertIn("--open", command)
        self.assertEqual(command[command.index("--host") + 1], "kimi")
        self.assertEqual(command[command.index("--port") + 1], "0")
        self.assertEqual(command[command.index("--workspace") + 1], str(ROOT))

    def test_discovered_random_server_opens_without_spawning(self) -> None:
        with mock.patch.object(launcher, "server_ready", return_value=False), \
             mock.patch.object(launcher.hook, "_discover_server", return_value=9123), \
             mock.patch.object(launcher.webbrowser, "open", return_value=True) as open_browser, \
             mock.patch.object(launcher.subprocess, "call") as call:
            self.assertEqual(launcher.main(), 0)
        open_browser.assert_called_once_with("http://127.0.0.1:9123/quick?host=kimi")
        call.assert_not_called()

    def test_existing_server_browser_failure_is_visible(self) -> None:
        with mock.patch.object(launcher, "server_ready", return_value=True), \
             mock.patch.object(launcher.webbrowser, "open", return_value=False):
            self.assertEqual(launcher.main(), 2)

    def test_packaged_launchers_include_python_fallbacks(self) -> None:
        vbs = (ROOT / "Open-Settings.vbs").read_text(encoding="utf-8")
        cmd = (ROOT / "Open-Settings.cmd").read_text(encoding="utf-8")
        sh = (ROOT / "Open-Settings.sh").read_text(encoding="utf-8")
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn('Array("py -3", "python", "python3")', vbs)
        self.assertIn("kimi_open_settings.py", vbs)
        self.assertNotIn("QuickReady", vbs)
        self.assertNotIn("--port 8765", vbs)
        self.assertIn("py -3", cmd)
        self.assertIn("python3", cmd)
        self.assertIn("kimi_open_settings.py", cmd)
        self.assertIn("python3", sh)
        self.assertIn("kimi_open_settings.py", sh)
        for name in ("Open-Settings.vbs", "Open-Settings.cmd", "Open-Settings.sh"):
            self.assertIn(name, package["files"])
            self.assertTrue((ROOT / name).is_file())

    def test_shell_launcher_syntax(self) -> None:
        sh = shutil.which("sh")
        if sh is None:
            self.skipTest("sh is not installed")
        probe = subprocess.run([sh, "-c", "true"], capture_output=True, text=True, timeout=15)
        if probe.returncode != 0:
            self.skipTest("sh cannot start in this environment: " + (probe.stderr or str(probe.returncode)))
        result = subprocess.run(
            [sh, "-n", str(ROOT / "Open-Settings.sh")],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
