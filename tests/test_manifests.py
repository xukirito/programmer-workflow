from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "programmer-workflow"
TEST_TMP = ROOT / ".tmp-tests"
TEST_TMP.mkdir(exist_ok=True)
tempfile.tempdir = str(TEST_TMP)


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise AssertionError(f"missing frontmatter: {path}")
    data = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data


class ManifestTests(unittest.TestCase):
    def test_kimi_manifest(self) -> None:
        data = json.loads((ROOT / "kimi.plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "programmer-workflow")
        self.assertEqual(data["sessionStart"]["skill"], "programmer-workflow")
        self.assertTrue((ROOT / data["skills"]).exists())
        self.assertEqual(data["agents"], "./agents/")
        self.assertTrue((ROOT / data["agents"]).is_dir())
        self.assertTrue((ROOT / data["systemPromptPath"]).exists())
        self.assertTrue((ROOT / data["commands"]).exists())
        self.assertLessEqual(len((ROOT / "SYSTEM.md").read_text(encoding="utf-8").encode("utf-8")), 32 * 1024)

    def test_claude_manifest(self) -> None:
        data = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "programmer-workflow")
        self.assertIn("description", data)
        self.assertTrue((ROOT / "skills").is_dir())
        self.assertTrue((ROOT / "commands").is_dir())
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["plugins"][0]["name"], "programmer-workflow")
        self.assertEqual(market["plugins"][0]["source"], "./")

    def test_skill_frontmatter(self) -> None:
        meta = read_frontmatter(SKILL / "SKILL.md")
        self.assertEqual(meta["name"], "programmer-workflow")
        self.assertRegex(meta["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        self.assertTrue(meta["description"])
        self.assertLessEqual(len(meta["description"]), 500, "DSH catalog description must fit 500 chars")
        for name in (
            "SKILL.md", "references/ask.md", "references/memory.md", "references/satisfaction.md",
            "references/context.md", "references/plan.md", "references/prompt-coach.md",
            "references/hosts.md", "references/safety.md",
            "scripts/companion.py", "templates/docs.html", "templates/prototype.html",
        ):
            self.assertTrue((SKILL / name).exists(), name)
        for role in (
            "programmer-leader", "programmer-code-editor", "programmer-docs-editor",
            "programmer-prototype-designer", "programmer-reviewer",
        ):
            role_root = ROOT / "skills" / role
            meta = read_frontmatter(role_root / "SKILL.md")
            self.assertEqual(meta["name"], role)
            self.assertLessEqual(len(meta["description"]), 500)
        self.assertTrue((ROOT / "skills" / "programmer-leader" / "references" / "orchestration.md").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-code-editor" / "references" / "debugging.md").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-code-editor" / "references" / "docs.md").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-code-editor" / "references" / "maintainability.md").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-workflow" / "workspace-layout.json").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-workflow" / "scripts" / "lib" / "office.py").is_file())
        for kind in ("docx", "xlsx", "pptx"):
            self.assertTrue((ROOT / "skills" / "programmer-docs-editor" / "formats" / kind / "SKILL.md").is_file())
            self.assertTrue((ROOT / "skills" / "programmer-docs-editor" / "formats" / kind / "LICENSE.txt").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-docs-editor" / "NOTICE.md").is_file())
        self.assertTrue((ROOT / "skills" / "programmer-prototype-designer" / "references" / "prototype.md").is_file())

    def test_all_skill_descriptions_and_office_bodies_are_chinese_first(self) -> None:
        for path in (ROOT / "skills").rglob("SKILL.md"):
            meta = read_frontmatter(path)
            self.assertRegex(meta["description"], r"[\u4e00-\u9fff]", f"Skill description must be Chinese-first: {path}")
        expected = {
            "docx": ("# DOCX 创建、编辑与分析", "## 编辑已有文档", "merge_runs.py"),
            "xlsx": ("# XLSX 创建、编辑与分析", "## 重算（文件含公式时必须执行）", "data_only=True"),
            "pptx": ("# PPTX 创建、编辑与分析", "### 视觉 QA（必须）", "pptxgenjs"),
        }
        for kind, markers in expected.items():
            text = (ROOT / "skills" / "programmer-docs-editor" / "formats" / kind / "SKILL.md").read_text(encoding="utf-8")
            self.assertGreaterEqual(len(re.findall(r"[\u4e00-\u9fff]", text)), 1000, f"Office Skill body must be Chinese: {kind}")
            for marker in markers:
                self.assertIn(marker, text)
            self.assertNotIn('description: "Use this skill', text)

    def test_general_protocol_has_unique_ownership_and_no_question_cap(self) -> None:
        general = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        ask = (SKILL / "references" / "ask.md").read_text(encoding="utf-8")
        self.assertIn("不设轮内数量上限", general)
        self.assertIn("轮内问题数量不设上限", ask)
        self.assertIn("同一轮的一份完整文本问卷", ask)
        self.assertNotIn("At most 3", ask)
        self.assertNotIn("最多 3 个问题", ask)
        self.assertIn("插件功能", general)
        self.assertNotIn("## 1.6 Adaptive", general)
        code = (ROOT / "skills" / "programmer-code-editor" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("调试是代码实现闭环的一部分", code)
        self.assertIn("工程文档与按需设计参考", code)
        self.assertNotIn("## 可维护性编程习惯", code)
        maintainability = (ROOT / "skills" / "programmer-code-editor" / "references" / "maintainability.md").read_text(encoding="utf-8")
        self.assertIn("底层资源保持清晰", maintainability)
        self.assertIn("可维护性优先于个人风格", maintainability)
        office = (ROOT / "skills" / "programmer-docs-editor" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Office 文档编辑专家", office)
        self.assertIn("Architecture/Features", office)
        self.assertIn("工程质量底线（所有代码任务始终加载）", code)
        self.assertIn("design_signals", code)
        self.assertIn("## 触发范围", maintainability)
        for name in ("leader.md", "executor.md", "complex-executor.md"):
            self.assertTrue((ROOT / "agents" / name).is_file())
        for name in ("code-worker.md", "docs-worker.md", "reviewer.md"):
            self.assertFalse((ROOT / "agents" / name).exists())

    def test_orchestration_documentation_commands_include_host(self) -> None:
        for path in (ROOT / "skills").rglob("*.md"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if "companion.py" in line and (" orchestration " in line or " context " in line):
                    self.assertIn("--host", line, f"missing explicit host: {path}: {line}")

    def test_commands_have_description(self) -> None:
        for path in (ROOT / "commands").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), path)
            self.assertIn("description:", text, path)

    def test_no_unresolved_tokens_in_package_files(self) -> None:
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".md", ".py", ".js", ".css", ".html", ".json", ".ps1", ".sh"}:
                continue
            if ".git" in path.parts or "demo-output" in path.parts or "templates" in path.parts or "tests" in path.parts or "scripts" in path.parts or path.name == "spec.json":
                continue
            if any(part.startswith(".tmp") for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            self.assertNotIn("{{WC_", text, f"unresolved template token in {path}")

    def test_dsh_plugin_manifest(self) -> None:
        plugin = ROOT / "dsh-plugin"
        pkg = json.loads((plugin / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["name"], "dsh-plugin-programmer-workflow")
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(pkg["version"], version)
        self.assertEqual(pkg["dsh"]["bundle"]["patch"], "./cordis.patch.yml")
        self.assertEqual(pkg["dsh"]["client"]["platform"], "web")
        for name in ("index.js", "client.js", "migration.html", "cordis.patch.yml", "icon.svg", "locale/zh.json", "locale/en.json"):
            self.assertTrue((plugin / name).exists(), name)
        for name in ("migrate-dsh-data.bat", "rollback-dsh-data.bat", "README.md"):
            self.assertTrue((plugin / "dsh-migration-tools" / name).exists(), name)
        self.assertIn("dsh-migration-tools/**", pkg["files"])
        client = (plugin / "client.js").read_text(encoding="utf-8")
        self.assertIn("migrationTarget", client)
        self.assertIn("migrationActionEnabled", client)
        self.assertIn("workflowMode", client)
        self.assertIn("启用 Agent 编排", client)
        self.assertIn("v ? 'adaptive' : 'off'", client)
        self.assertIn("kimiMigrationTools", client)
        self.assertNotIn("requireRunConsent", client)
        self.assertIn("aria-label", client)
        self.check_dsh_client_contract(pkg, client)
        host = (plugin / "index.js").read_text(encoding="utf-8")
        self.assertIn("validateConfigInput", host)
        self.assertIn("plugin-migration/prepare", host)
        self.assertIn("runtimeMigrationSupported", host)
        # Stage 2 contract: paired scripts, rollback launcher, no host fallback.
        self.assertIn("STAGE2_ROLLBACK", host)
        self.assertIn("rollbackLauncher", host)
        self.assertIn("PROGRAMMER_WORKFLOW_CLI", host)
        self.assertIn("unknown host", host)
        patch = (plugin / "cordis.patch.yml").read_text(encoding="utf-8")
        self.assertIn("id: programmer-workflow", patch)
        self.assertIn("dsh-plugin-programmer-workflow", patch)
        migration = (plugin / "migration.html").read_text(encoding="utf-8")
        self.assertIn("dsh-migration-tools", migration)
        self.assertNotIn("https://", migration)
        node = os.environ.get("WC_NODE")
        if node:
            proc = subprocess.run([node, "--check", str(plugin / "index.js")], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # The Client bundle is served as a classic browser script. `node --check
            # client.js` would parse it as ESM (package.json says "type": "module")
            # and accept `import`/`export`, which is exactly how an incompatible
            # bundle passed review: check a CommonJS copy so module syntax fails.
            classic = TEST_TMP / ("client-" + uuid.uuid4().hex + ".cjs")
            classic.write_text(client, encoding="utf-8")
            try:
                proc = subprocess.run([node, "--check", str(classic)], capture_output=True, text=True, encoding="utf-8", errors="replace")
                self.assertEqual(proc.returncode, 0, proc.stderr)
            finally:
                classic.unlink(missing_ok=True)

    def check_dsh_client_contract(self, pkg: dict, client: str) -> None:
        """Assert the Client half uses DSH's real loading protocol.

        DSH serves `dsh.client` bundles as classic scripts into the page's
        `window.__ModuleLoader__` lazy-CJS facade: the script only registers a
        factory (`factory(require)` -> module exports) whose `apply(ctx)` owns
        the Slot registrations. ESM syntax and a plain-returned registration
        object both load "without registering" and the Plugins page reports a
        sync failure while the Host enable state stays unchanged.
        """
        self.assertEqual(pkg["dsh"]["client"]["platform"], "web")
        self.assertTrue(pkg["dsh"]["client"].get("immediately"), "client must load at boot")
        self.assertIn('"./client"', json.dumps(pkg["exports"]))
        self.assertTrue(client.startswith("window.__ModuleLoader__.load({"), "client bundle must register a factory")
        self.assertIn("id: 'dsh-plugin-programmer-workflow'", client)
        self.assertIn("factory(require)", client)
        self.assertIn("require('react')", client)
        self.assertNotIn("from 'react'", client)
        self.assertIsNone(
            re.search(r"^\s*(?:import|export)\b", client, re.MULTILINE),
            "classic script: no top-level import/export",
        )
        self.assertIn("inject: ['slots']", client)
        self.assertIn("ctx.slots.inject('settings.section'", client)
        self.assertIn("ctx.slots.register({", client)
        self.assertIn("name: 'settings.section'", client)
        # Restored settings-page features: reset and the migration prompt (its
        # `promptMigration` switch is a real setting again, not dead config).
        self.assertIn("reset: true", client)
        self.assertIn("恢复默认", client)
        self.assertIn("promptMigration", client)
        self.assertIn("shell.overlay", client)
        self.assertIn("ctx.slots.inject('shell.overlay'", client)

    def test_rollback_batch_initializes_variables_before_using_them(self) -> None:
        """`:RollbackOne` must not test `%SRC%` before `set "SRC=%~1"`.

        The tools bat is GBK (`chcp 936`); decoding with `gbk` also guards the
        encoding. An empty `%SRC%` made `if not exist "" if not exist ".old"`
        true, so the shipped DSH rollback always reported "Neither source nor
        backup exists" and returned 1.
        """
        text = (ROOT / "dsh-plugin" / "dsh-migration-tools" / "rollback-dsh-data.bat").read_text(encoding="gbk")
        block = text.split(":RollbackOne", 1)[1]
        set_index = block.index('set "SRC=%~1"')
        check_index = block.index('if not exist "%SRC%\\"')
        self.assertLess(set_index, check_index, "SRC must be assigned before the existence check")
        self.assertIn("rollback-dsh-log.txt", text)

    def test_apache_license_community_feedback_and_ai_disclosure(self) -> None:
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", license_text)
        self.assertIn("Version 2.0", license_text)
        self.assertNotIn("MIT License", license_text)
        for path in (ROOT / "package.json", ROOT / "kimi.plugin.json", ROOT / ".claude-plugin" / "plugin.json"):
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["license"], "Apache-2.0")
        package_files = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["files"]
        self.assertIn("NOTICE", package_files)
        self.assertIn("AI-DISCLAIMER.md", package_files)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for marker in ("使用场景征集", "所有分享均为自愿", "Apache-2.0", "商用", "AI 辅助与使用免责声明"):
            self.assertIn(marker, readme)
        english = (ROOT / "README.en.md").read_text(encoding="utf-8")
        for marker in ("Usage scenario invitation", "entirely voluntary", "commercial use", "AI assistance"):
            self.assertIn(marker, english)
        template = (ROOT / ".github" / "ISSUE_TEMPLATE" / "usage-scenario.md").read_text(encoding="utf-8")
        for marker in ("行业 / 领域", "使用的主要功能", "一个具体的使用例子", "你觉得可以改进的地方", "可跳过任何字段"):
            self.assertIn(marker, template)
        cases = (ROOT / "docs" / "Community-Cases.md").read_text(encoding="utf-8")
        self.assertIn("只有征得明确同意后才添加", cases)
        self.assertIn("不构成本项目或维护者对其组织、产品的背书", cases)
        disclosure = (ROOT / "AI-DISCLAIMER.md").read_text(encoding="utf-8")
        self.assertIn("AI 辅助", disclosure)
        self.assertIn("不缩减使用者在 Apache-2.0 下享有的权利", disclosure)
        self.assertIn("English", disclosure)
        self.assertTrue((ROOT / "NOTICE").is_file())

    def test_dsh_root_package(self) -> None:
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["name"], "dsh-plugin-programmer-workflow")
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(pkg["version"], version)
        self.assertEqual(pkg["dsh"]["bundle"]["patch"], "./dsh-plugin/cordis.patch.yml")
        self.assertEqual(pkg["dsh"]["client"]["platform"], "web")
        self.assertIn('"./client"', json.dumps(pkg["exports"]))
        self.assertIn("dsh-plugin/**", pkg["files"])
        self.assertIn("skills/**", pkg["files"])
        for name in ("programmer-workflow", "programmer-leader", "programmer-code-editor", "programmer-docs-editor", "programmer-prototype-designer", "programmer-reviewer"):
            self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file())
        self.assertIn("commands/**", pkg["files"])
        self.assertIn("Open-Settings.vbs", pkg["files"])
        self.assertTrue((ROOT / "Open-Settings.vbs").is_file())
        self.assertTrue((ROOT / "dsh-plugin" / "client.js").is_file())
        client = (ROOT / "dsh-plugin" / "client.js").read_text(encoding="utf-8")
        self.assertIn("sidebar.footer.action", client)
        self.assertIn("BalanceChip", client)
        self.assertIn("max-width:300px", client)
        self.assertIn("@container (max-width: 300px)", client)
        self.assertIn("@container (max-width: 220px)", client)
        self.assertIn("box-sizing:border-box", client)
        self.assertIn("screenshotEnabled", client)
        host = (ROOT / "dsh-plugin" / "index.js").read_text(encoding="utf-8")
        self.assertIn("/programmer-workflow/balance", host)
        self.assertIn("screenshotCommand", host)
        self.assertIn("ensureBundledSkill", host)

    def test_version_fields_are_consistent(self) -> None:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertGreaterEqual(tuple(int(part) for part in version.split(".")), (0, 2, 0),
                                "never downgrade an installed 0.2.0 copy")
        documents = {
            "package.json": json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"],
            "dsh-plugin/package.json": json.loads((ROOT / "dsh-plugin" / "package.json").read_text(encoding="utf-8"))["version"],
            "kimi.plugin.json": json.loads((ROOT / "kimi.plugin.json").read_text(encoding="utf-8"))["version"],
            ".claude-plugin/plugin.json": json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"],
            ".claude-plugin/marketplace.json": json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))["plugins"][0]["version"],
        }
        for name, value in documents.items():
            self.assertEqual(value, version, name)
        host = (ROOT / "dsh-plugin" / "index.js").read_text(encoding="utf-8")
        self.assertIn(f"const VERSION = '{version}'", host)
        config_py = (SKILL / "scripts" / "lib" / "config.py").read_text(encoding="utf-8")
        self.assertIn(f'PLUGIN_VERSION = "{version}"', config_py)
        companion = (SKILL / "scripts" / "companion.py").read_text(encoding="utf-8")
        self.assertIn(f'VERSION = "{version}"', companion)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"[{version}]", changelog)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(version, readme)

    def test_settings_surfaces_explain_lead_and_kimi_provider(self) -> None:
        settings_js = (SKILL / "templates" / "settings.js").read_text(encoding="utf-8")
        settings_html = (SKILL / "templates" / "settings.html").read_text(encoding="utf-8")
        client = (ROOT / "dsh-plugin" / "client.js").read_text(encoding="utf-8")
        for text in (settings_js, settings_html, client):
            self.assertIn("仅 DSH", text)
        self.assertIn("secondary_model", settings_js)
        self.assertIn("secondary_model", client)
        self.assertIn("不会自动派发或切换", settings_html)
        self.assertIn("data-role-provider-hint", settings_js)
        self.assertIn("providerOnKimi", client)
        for text in (settings_js, client):
            self.assertIn("例如 kimi-code/k3.1-pro", text)
            self.assertIn("例如 deepseek-flash", text)
            self.assertIn("最终语义评审也使用该路由", text)
            self.assertIn("roleFieldPlaceholder", text)
        guide = (SKILL / "templates" / "model-guide.html").read_text(encoding="utf-8")
        for alias in ("kimi-code/k3.1-pro", "kimi-code/k3.1-pro-highspeed", "kimi-code/kimi-for-coding", "kimi-code/kimi-for-coding-highspeed"):
            self.assertIn(alias, guide)
        self.assertNotIn("<code>kimi-code/k3</code>", guide)
        self.assertNotIn("kimi-code/k3-256k", guide)
        self.assertIn("2026-12-18", guide)
        self.assertIn("deepseek-official", guide)
        self.assertIn("deepseek-account", guide)
        self.assertIn("不是稳定的 alias", guide)
        self.assertIn("data-model-guide-link", settings_html)
        self.assertIn('class="pwf-btn pwf-model-guide"', settings_html)
        self.assertIn("window.location.assign('/model-guide?host=' + encodeURIComponent(state.host))", settings_js)
        self.assertIn("window.location.assign('/programmer-workflow/model-guide?host=' + host)", client)
        self.assertIn("pwf-model-guide", client)
        # The Kimi page must not present a DSH memory import entry.
        settings_py = (SKILL / "scripts" / "lib" / "settings.py").read_text(encoding="utf-8")
        self.assertIn("DSH 记忆不跨宿主", settings_py)
        self.assertNotIn("DSH 旧记忆", settings_html)

    def test_orchestration_default_and_off_mode_guidance(self) -> None:
        leader = (ROOT / "skills" / "programmer-leader")
        skill = (leader / "SKILL.md").read_text(encoding="utf-8")
        reference = (leader / "references" / "orchestration.md").read_text(encoding="utf-8")
        for text in (skill, reference):
            self.assertIn("agentOrchestrationMode", text)
            self.assertIn("routine", text)
            self.assertIn("complex", text)
        self.assertIn("不创建独立 Router", skill)
        self.assertIn("off", reference)
        self.assertIn("不创建完整 run", reference)
        self.assertIn("single_delegate", reference)
        self.assertIn("requested_route_unconfigured", reference)
        self.assertIn("不得替用户改配置", reference)
        common_py = (SKILL / "scripts" / "lib" / "common.py").read_text(encoding="utf-8")
        self.assertIn('"agentOrchestrationMode": "adaptive"', common_py)
        self.assertIn('("lead", "routine", "complex")', common_py)
        host = (ROOT / "dsh-plugin" / "index.js").read_text(encoding="utf-8")
        self.assertIn("agentOrchestrationMode: 'adaptive'", host)
        client = (ROOT / "dsh-plugin" / "client.js").read_text(encoding="utf-8")
        self.assertIn("agentOrchestrationMode: 'adaptive'", client)
        settings_html = (SKILL / "templates" / "settings.html").read_text(encoding="utf-8")
        for text in (client, settings_html):
            self.assertIn("token 成本更高", text)
            self.assertIn("简单任务仍直接处理", text)
            self.assertIn("不会静默开启", text)
            self.assertIn("code/docs/prototype/reviewer", text)

    def test_kimi_settings_surface(self) -> None:
        manifest = json.loads((ROOT / "kimi.plugin.json").read_text(encoding="utf-8"))
        for forbidden in ("settings", "configFile", "apps", "inject"):
            self.assertNotIn(forbidden, manifest, f"Kimi manifest must not extend with {forbidden}")
        self.assertTrue(manifest.get("hooks"), "Kimi SessionStart hook starts the quick settings server")
        self.assertEqual(manifest["hooks"][0]["event"], "SessionStart")
        self.assertIn("kimi_settings_hook.py", manifest["hooks"][0]["command"])
        self.assertEqual(manifest.get("homepage"), "https://github.com/xukirito/programmer-workflow")
        self.assertEqual(manifest["interface"]["defaultLocale"], "zh-CN")
        self.assertTrue((ROOT / str(manifest["interface"]["locales"]).strip("./") / "zh-CN.json").is_file())

        command = ROOT / "commands" / "settings.md"
        self.assertTrue(command.is_file())
        text = command.read_text(encoding="utf-8")
        self.assertIn("description:", text)
        self.assertIn("companion.py", text)
        self.assertIn("settings --host kimi", text)
        self.assertIn("--workspace .", text)
        self.assertIn("--open", text)
        self.assertIn("plugins/managed", text)
        self.assertIn("后台", text)
        self.assertNotIn("~/.kimi-code/skills", text)

        templates = SKILL / "templates"
        for name in ("settings.html", "settings.css", "settings.js", "model-guide.html", "model-guide.css", "model-guide.js"):
            self.assertTrue((templates / name).is_file(), name)

        html = (templates / "settings.html").read_text(encoding="utf-8")
        for dom_id in (
            'id="pwf-app"', 'id="pwf-host-tabs"', 'id="pwf-section-nav"',
            'id="pwf-content"', 'id="pwf-savebar"',
        ):
            self.assertIn(dom_id, html)
        for marker in ('role="switch"', 'aria-checked', 'aria-pressed', 'aria-live', 'data-section=', 'data-field=', 'data-orchestration-toggle', '启用 Agent 编排'):
            self.assertIn(marker, html)
        self.assertNotIn(" onclick=", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("http://", html)

        css = (templates / "settings.css").read_text(encoding="utf-8")
        for token in ("#F6F7FB", "#0F1420", "#4F46E5", "#818CF8", "prefers-color-scheme", "prefers-reduced-motion", ":focus-visible"):
            self.assertIn(token, css)
        self.assertNotIn("linear-gradient", css)
        self.assertNotIn("url(http", css)
        self.assertNotIn("backdrop-filter", css)

        script = (templates / "settings.js").read_text(encoding="utf-8")
        self.assertIn("X-Programmer-Workflow-Token", script)
        self.assertIn("location.hash", script)
        self.assertIn("aria-checked", script)
        self.assertIn("未保存修改", script)
        self.assertIn("enabled ? 'adaptive' : 'off'", script)
        self.assertIn("event.preventDefault()", script)
        self.assertIn("window.history.replaceState", script)
        self.assertIn("encodeURIComponent(state.token)", script)
        self.assertNotIn("eval(", script)
        self.assertNotIn("document.write", script)
        self.assertNotIn("innerHTML", script)
        self.assertNotIn("http://", script)
        self.assertNotIn("https://", script)

        node = os.environ.get("WC_NODE")
        if node:
            proc = subprocess.run([node, "--check", str(templates / "settings.js")], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(proc.returncode, 0, proc.stderr)

    @unittest.skipUnless(os.name == "nt", "PowerShell installer is Windows-only")
    def test_installer_dry_run(self) -> None:
        pwsh = None
        for candidate in ("pwsh.exe", "powershell.exe"):
            from shutil import which
            found = which(candidate)
            if found:
                pwsh = found
                break
        if not pwsh:
            self.skipTest("PowerShell not available")
        tmp = TEST_TMP / ("install-" + uuid.uuid4().hex)
        tmp.mkdir()
        try:
            proc = subprocess.run(
                [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                 "-DryRun", "-Targets", "agents", "-HomeDir", str(tmp), "-ProjectRoot", str(tmp)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            self.assertEqual(proc.returncode, 0, output)
            self.assertIn("would install", output.lower())
            proc = subprocess.run(
                [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                 "-DryRun", "-Targets", "codebuddy", "-HomeDir", str(tmp), "-ProjectRoot", str(tmp)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            self.assertEqual(proc.returncode, 0, output)
            self.assertIn(".codebuddy", output)
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(os.name == "nt", "PowerShell installer is Windows-only")
    def test_installer_bootstrap_preserves_utf8(self) -> None:
        from shutil import which
        pwsh = which("pwsh.exe") or which("powershell.exe")
        if not pwsh:
            self.skipTest("PowerShell not available")
        tmp = TEST_TMP / ("bootstrap-" + uuid.uuid4().hex)
        tmp.mkdir()
        agents = tmp / "AGENTS.md"
        agents.write_text("# 中文标题\n\n项目约定：先给结论。\n", encoding="utf-8")
        try:
            install = subprocess.run(
                [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                 "-Targets", "project", "-ProjectRoot", str(tmp), "-HomeDir", str(tmp), "-Bootstrap"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            text = agents.read_text(encoding="utf-8")
            self.assertIn("中文标题", text)
            self.assertEqual(text.count("<!-- programmer-workflow:start -->"), 1)
            for name in ("programmer-workflow", "programmer-leader", "programmer-code-editor", "programmer-docs-editor", "programmer-prototype-designer", "programmer-reviewer"):
                self.assertTrue((tmp / ".agents" / "skills" / name / "SKILL.md").is_file())
            uninstall = subprocess.run(
                [pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                 "-Targets", "project", "-ProjectRoot", str(tmp), "-HomeDir", str(tmp), "-Uninstall"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            self.assertEqual(uninstall.returncode, 0, uninstall.stdout + uninstall.stderr)
            text = agents.read_text(encoding="utf-8")
            self.assertIn("中文标题", text)
            self.assertEqual(text.count("<!-- programmer-workflow:start -->"), 0)
            self.assertFalse((tmp / ".agents" / "skills" / "programmer-workflow").exists())
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
