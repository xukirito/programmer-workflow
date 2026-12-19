# AGENTS.md · Programmer Workflow repository

This repository builds a portable Agent Skill / plugin. The installable payloads are the universal rules in `skills/programmer-workflow/` plus the role skills `programmer-leader`, `programmer-code-editor`, `programmer-docs-editor`, `programmer-prototype-designer`, and `programmer-reviewer`; the root also holds host manifests, installers, examples, tests, and this project's own docs.

## Read first

- `README.md` — concise user-facing capabilities, host roots, commands and safety boundaries.
- `skills/programmer-workflow/SKILL.md` — the universal rules every agent follows; no leader, expert-implementation, or plugin-feature tutorials.
- `skills/programmer-leader/SKILL.md` and the other role `SKILL.md` files — role-specific behavior; load only the relevant role and its owned reference files.
- `docs/spec.json` — the spec used to generate this project's own `docs/Architecture.html` and `docs/Features.html`.

## Development rules

- **Quality before token reduction**: simple tasks stay direct; complex tasks use minimal sufficient context and bounded orchestration. Never accept a token-saving change that lowers requirement compliance, test reliability, or review quality.
- **Skill loading has explicit quality boundaries**: core engineering invariants always apply; `maintainability.md` loads for explicit architecture/refactor requests or triage `design_signals` covering public contracts, cross-module/shared state, state machines, concurrency, resource lifecycle and extension points. Never drop those constraints to save tokens.
- **Do not hand-edit generated HTML** (`docs/Architecture.html`, `docs/Features.html`, `examples/demo-output/*.html`, `Prototype.html`). Edit the spec or templates and re-render.
- **Keep `SKILL.md` frontmatter description ≤ 500 chars** (DSH catalog limit). The test suite checks it.
- **Skill documentation is Chinese-first.** New and ported `SKILL.md` descriptions and explanatory bodies use Chinese; code, commands, format identifiers and license texts retain their original form. The manifest tests check this convention.
- **Core has no third-party runtime dependencies.** Python standard library only for memory/orchestration/settings; HTML/CSS/JS works offline with no CDN. The optional Office backend may use the isolated, explicitly approved Python/Node packages and system tools listed by `office doctor`; Office scripts require Python 3.10+ while core remains 3.8+. `office prepare` is always dry-run and never installs automatically.
- **Keep the review contract stable**: `wc-data` JSON, `spec_hash`, localStorage key, review JSON fields.
- **Project licensing and community boundaries.** The root project is Apache-2.0; retain LICENSE/NOTICE and third-party notices. Usage-story sharing is voluntary and community cases require explicit publication consent. AI-assisted development is disclosed in AI-DISCLAIMER.md without adding usage restrictions.
- **Sanitize prototype HTML** in `lib/render/spec.py`; never add `eval`, inline event handlers, or remote resources.
- **Memory defaults are tested** with temporary homes; do not write into the real `<DSH_HOME>/programmer-workflow` during development.
- **Windows paths** contain spaces in some environments; quote them in commands and HTML examples.
- **Execution policy**: this machine may block `.ps1`; use `pwsh -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 ...` or the test's bypassed invocation.

## Regenerate artifacts

```bash
python tests/run_tests.py
python skills/programmer-workflow/scripts/companion.py docs --host dsh --spec docs/spec.json --out docs
python skills/programmer-workflow/scripts/companion.py prototype --host dsh --spec examples/prototype.sample.json --out examples/demo-output/Prototype.html
```

To rebuild the example prototype spec:

```bash
python examples/build_prototype_spec.py
```

## Test expectations

- Python 3.8+ (3.8 is supported even though it is EOL).
- `tests/run_tests.py` auto-detects Node on PATH for JS/host checks; `WC_NODE` may override the binary. If neither is available, those checks are skipped. `WC_SKIP_NODE=1` (or `WC_NODE=none`) skips them explicitly. Node lower than the `package.json` `engines` requirement prints one warning; tests inside a sandbox that forbids piped child stdio report explicit `SKIP:` lines for real-spawn checks while keeping the injected-runner assertions.
- Tests use `.tmp-tests/` under the workspace because the host sandbox may deny the system temp directory.
- The installer DryRun test is Windows-only and uses `-ExecutionPolicy Bypass`.

## Package layout

- `skills/programmer-workflow/scripts/companion.py` — CLI entry (including `settings`).
- `skills/programmer-workflow/scripts/lib/` — shared memory/recall, bounded project context, direct/single_delegate/run triage, same-file locks, prompt coaching, conservative workspace tidy, opt-in feedback, scan, debug, stall, render, strict `config.py`, local `settings.py`, environment preflight and model-vision `screenshot.py` capture.
- `skills/programmer-leader/` — leader behavior and orchestration reference; `skills/programmer-code-editor/` owns source, engineering Markdown/Architecture/Features, debugging and rollback; `skills/programmer-docs-editor/` owns Word/Excel/PowerPoint, adapted Anthropic format Skills and same-A revision protocol; `skills/programmer-prototype-designer/` owns prototypes, and `skills/programmer-reviewer/` owns read-only review. `agents/` contains only leader/executor/complex-executor bindings without model frontmatter.
- `skills/programmer-workflow/scripts/lib/office.py` — optional dependency doctor/dry-run preparation, OOXML package checks, macro preservation, hidden work copies, concurrent-hash rejection and atomic same-A updates.
- `skills/programmer-workflow/workspace-layout.json` — machine-readable source/runtime/install ownership; workspace tidy is dry-run first and hash-reversible.
- `skills/programmer-workflow/scripts/platform/` — Windows capture helper; writes UTF-8 and requires a UTF-8 BOM for Windows PowerShell 5.
- `skills/programmer-workflow/templates/` — `base.css`, `docs.*`, `prototype.*`, `review.js`, `settings.html/css/js`.
- `kimi.plugin.json` + `SYSTEM.md` + `commands/` + `scripts/kimi_settings_hook.py` + `scripts/kimi_open_settings.py` + `Open-Settings.{vbs,cmd,sh}` — Kimi plugin surface; Windows users double-click VBS or CMD, Linux users run the shell launcher, while `settings.md` remains the fallback.
- `.claude-plugin/plugin.json` + `.claude-plugin/marketplace.json` — Claude Code plugin surface.
- `dsh-plugin/` — DeepSeek Harness Host/Client plugin: per-host Settings, config/status, two-stage migration preparation and `migration.html`.
- `dsh-plugin/dsh-migration-tools/` — bundled DSH runtime migration/rollback scripts, generated into target-bound launchers by Settings.
- `docs/Install.html` / `docs/Migration.html` — three-host install guide and migration tutorial.
- `docs/Community-Cases.md` + `.github/ISSUE_TEMPLATE/usage-scenario.md` — voluntary scenario feedback and consent-gated community cases.
- `LICENSE` + `NOTICE` + `AI-DISCLAIMER.md` — Apache-2.0, third-party attribution and bilingual AI-assisted development disclosure.
- `docs/GitHub-Publish.md` / `docs/Reinstall-DSH.md` — maintainer publish steps and data-preserving DSH reinstall.
- `README.en.md` / `CHANGELOG.md` — English entry point and version/limitations log.
- `install.ps1` / `install.sh` — copy skills and optional managed bootstrap blocks (including CodeBuddy project target).
- `bootstrap/*.example` — manual snippets; not auto-loaded (the `.example` suffix keeps agents from treating them as project instructions).

## Using the skill in this repo

The skill is installed at `.agents/skills/programmer-workflow/` for project-level discovery after running:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets project -ProjectRoot . -HostId dsh -Bootstrap
# CodeBuddy users can add: -Targets codebuddy (writes .codebuddy/skills + CODEBUDDY.md)
# Generic project: -HostId generic
```

Start a new session to load it. The managed block appended to this file runs `boot` before tasks.

<!-- programmer-workflow:start -->
## Programmer Workflow (managed)

At the start of every task, load the `programmer-workflow` skill if it is available. Before acting, run:

```
python ".agents\skills\programmer-workflow\scripts\companion.py" boot --host dsh --workspace .
```

Obey **active** memory entries. Treat **proposed** entries as suggestions that need the user's approval first. If active memory conflicts with the user's current instruction, ask which one to keep. Follow only the general rules in programmer-workflow; load leader/execution expert skills by role, and trigger screenshot, migration, settings and balance only as plugin features. Do not edit this block by hand; the installer owns it.
<!-- programmer-workflow:end -->
