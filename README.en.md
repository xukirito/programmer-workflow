# Programmer Workflow

[中文](README.md) | English

Review-first working memory, stall recovery, instrumented debugging, offline architecture/feature docs and
design prototypes for coding agents — portable across DeepSeek Harness, Kimi Code, CodeBuddy, Claude Code,
Cursor and Codex.

[![version](https://img.shields.io/badge/version-0.2.3--preview-orange)](CHANGELOG.md)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![python](https://img.shields.io/badge/python-3.8%2B-blue)](skills/programmer-workflow/scripts/companion.py)
[![hosts](https://img.shields.io/badge/hosts-DSH%20%7C%20Kimi%20%7C%20CodeBuddy%20%7C%20Claude%20%7C%20Cursor%20%7C%20Codex-informational)](#compatibility)

> **v0.2.3 preview.** DSH installs from the GitHub root package; Kimi uses the official `/plugins install`.
> Config fields, review contracts and the DSH client bundle may still change. Real-host migration has not
> been verified by this plugin; see [Compatibility](#compatibility) and [docs/Migration.html](docs/Migration.html).

## What it does

- **Full memory lifecycle** — boot reads only `active`; relevant entries are recalled per task. Explicit
  remember requests, durable decisions, repeated evidence and handoffs create candidates, but inferred habits
  stay `proposed`. Compaction/archive requires review and never happens merely because time passed.
- **Three execution paths + dynamic experts** — `direct` keeps work with the current agent,
  `single_delegate` uses one bounded subagent, and `run` requires at least two separable tickets. Lead always
  follows the live session model. Missing routes transparently fall back to that model without pretending a
  requested model ran; full runs retain same-file locking and one final semantic review.
- **Engineering constraints stay explicit** — all code tasks preserve skeleton boundaries, contracts, dependencies,
  state invariants, resource ownership and verification. Explicit design work or triage `design_signals` adds
  `maintainability.md`; progressive disclosure never removes those constraints.
- **Incremental project context** — architecture, feature, hardware, protocol, SDK and API summaries carry evidence
  hashes. Boot reads only the short index; verified changes update only affected topics.
- **Opt-in smart prompt coaching** — structured multi-request prompts continue directly; only unclear goals or
  high-risk boundaries pause. Non-blocking suggestions never stop the task, and manual checks accept any length.
- **Workspace artifact hygiene** — Source/Runtime/Install separation, dry-run-first `workspace audit/tidy`,
  hash-checked rollback, and a seven-day reminder only when known artifacts need attention.
- **Plan / full-authority workflow** — `plan` writes `.programmer-workflow/plans/plan.md` / `plan.html` and waits for your approval;
  `full-authority` skips routine approvals but still confirms destructive operations. This is plugin policy,
  never a replacement for the host's own permissions.
- **Complete questioning and stall recovery** — complex requirements are clarified in one round with no
  artificial question cap; if the structured tool is too small, one complete text questionnaire is used instead.
  Repeated rejection counts as failed attempts and triggers a stop plus concrete direction choices.
- **Debug loop** — tagged logs, captured output, `TRIAGE.md`, and one hypothesis at a time.
- **Environment preflight** — probe the workspace OS/shell/commands once, cache it, and check an
  executable before `run`; a cross-OS target is never executed locally.
- **Screenshot / model vision / clipboard** — `/screenshot` or `/截图` captures a named window or
  screen and copies the PNG; the Agent reads text with the model's own vision capability, never local OCR.
- **DSH balance and real usage** — two lines show official wallets and today/last-7-day tokens. Hover/focus
  opens request details; the card opens official usage and a separate button refreshes. Incremental session-log
  counters contain no prompt/response bodies or credentials and never estimate cost.
- **Offline docs and prototypes** — `Architecture.html`, `Features.html` and `Prototype.html` are
  single-file, searchable, reviewable HTML. Source and engineering documents belong to code skill; docs skill
  is for Word/Excel/PowerPoint with host backends, an adapted Anthropic backend, and atomic same-A revisions.

Only the Python standard library and a browser are required for the core workflow. The optional Office backend
uses isolated Python/Node packages plus Pandoc, LibreOffice and Poppler; `office prepare` is always dry-run and
never installs automatically.

## Compatibility

“Supported” means the code path exists and has contract/temporary-directory tests. “Verified” means it was
run against real host data. This repository never turns “a script exists” into “the plugin verified it”.

| Host | Install entry | Default plugin data root | Settings UI | Runtime-data migration | Verification |
|---|---|---|---|---|---|
| **DeepSeek Harness** | `dsh plugin --profile web add github:xukirito/programmer-workflow` (or root `add .`) | `<DSH_HOME>/programmer-workflow` (`~/.dsh/...`) | Yes (Settings → Programmer Workflow) | Built-in migrate + rollback (stage 2) | Root-package install applied; temp-dir/contract tests; real migration not verified |
| **Kimi Code** | `/plugins install` or `install.ps1 -Targets kimi` | `<KIMI_HOME>/programmer-workflow` (`~/.kimi-code/...`) | Yes (command/launcher opens the local page) | Needs a user-supplied migrate + rollback tool pair | Local server + Chromium E2E; real Kimi session not verified |
| **CodeBuddy** | project `.codebuddy/skills` + `CODEBUDDY.md` | `<CODEBUDDY_HOME>/programmer-workflow` | Local page switch (`--host codebuddy`) | **Not adapted** | Installer/manifest tests; end-to-end not verified |
| **Claude Code** | `install.ps1 -Targets claude` / `.claude-plugin` | `~/.claude/programmer-workflow` | No | **Not adapted** | Manifest/install tests; marketplace flow not verified |
| **Cursor** | `install.ps1 -Targets cursor` | `~/.cursor/programmer-workflow` | No | **Not adapted** | Install-path/skill tests |
| **Codex** | `install.ps1 -Targets codex` | `~/.codex/programmer-workflow` | No | **Not adapted** | Install-path/skill tests |
| **Generic** | `.agents/skills` + `AGENTS.md` bootstrap | `~/.programmer-workflow` (`--host generic`) | No | Not provided | Temp-dir tests |

Notes:

- Tested with DSH `0.2.1-rc.5` on Windows, Python 3.8 and Node 18. DSH upgrades can change the client
  contract; check the DSH plugin page for a sync error and reinstall the local bundle.
- The DSH desktop app currently ships Windows installers; `install.sh` covers skill installs on macOS/Linux.
- Each host has its own data root. There is no shared cross-host memory and no non-DSH fallback to `.dsh`.
  DSH memory (`<DSH_HOME>/programmer-workflow`) is never discovered or imported by Kimi/CodeBuddy, and a
  manual `--source` path cannot bypass that rule; the old files are left untouched. The pre-isolation
  shared root `~/.workflow-companion` remains a one-time, explicit import only. To move DSH data, export
  it inside DSH, review it, and then create independent memory in the target host.

## Quick start

### DeepSeek Harness

The repository root is a normal DSH package, so install it from GitHub like `dsh-plugin-whale-pet`:

```powershell
dsh plugin --profile web add github:xukirito/programmer-workflow
```

Or install the local root (`dsh plugin --profile web add .`). The package contains the Skill, commands
and Host/Client halves; Host startup copies the bundled Skill to `<DSH_HOME>/skills/programmer-workflow`
when it is absent. **Settings → Programmer Workflow** should appear after a restart/refresh. If an old
`@local/programmer-workflow` bundle is still installed, remove it first.

To install by typing only `dsh-plugin-programmer-workflow` in the GUI's **Plugins → Add plugin** field,
the package must be published to npm first (the GUI passes a bare name to pnpm). Publish once with:

```powershell
npm login
npm publish --access public
```

See [docs/Publish-NPM.md](docs/Publish-NPM.md). Before publishing, use the GitHub URL or local path.
`dsh-programmer-workflow` is a different name; the package is `dsh-plugin-programmer-workflow`.

`install.ps1` remains available for the managed `AGENTS.md` bootstrap or offline installs:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets dsh -HostId dsh -Bootstrap
```

Verify:

```powershell
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" doctor --host dsh --workspace .
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" env probe --host dsh --workspace .
```

Use `$env:DSH_HOME` instead of `$env:USERPROFILE\.dsh` when DSH uses a custom home.

### Kimi Code / CodeBuddy / Claude Code / Cursor / Codex

```powershell
# Kimi Code
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets kimi -HostId kimi -Bootstrap

# CodeBuddy (project-level)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets codebuddy -ProjectRoot "F:\work\my-app" -Bootstrap

# Claude Code
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets claude -HostId claude -Bootstrap

# Cursor / Codex
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets cursor -HostId cursor -Bootstrap
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Targets codex -HostId codex -Bootstrap
```

### Local settings page (Kimi Code / CodeBuddy / DSH)

After changing a local source installation, reinstall the same directory with `/plugins install <repository-root>`
(or remove and re-add it in the plugin manager). Kimi runs the copied `plugins/managed` snapshot; restarting alone
does not synchronize newer source files. Check the new version in plugin details, then start a new session.
There are two configuration entries:

1. Send `/programmer-workflow:settings` in the Kimi chat input (not CMD), or use the terminal command below.
2. On Windows, double-click `Open-Settings.vbs` without a model turn or command entry. Use either
   `<repository-root>\Open-Settings.vbs` or the installed copy at
   `<KIMI_HOME>\plugins\managed\programmer-workflow\Open-Settings.vbs` (`%USERPROFILE%\.kimi-code` by default).
   It tries `py -3`, `python` and `python3`, waits for the service, and reuses an existing instance.

If the VBS launcher fails, run `Open-Settings.cmd` in the same directory to see the detailed error. On Linux,
run `./Open-Settings.sh` (or `sh Open-Settings.sh`). Both scripts reuse a running service or start it in the
foreground and open the default browser. Keep the launchers next to the plugin files; Python 3.8+ is still required.
Kimi may not render homepage links for custom plugins, so do not rely on that entry.
If a local install fails with `EPERM ... symlink`, remove stale `.tmp-tests/pwf-host-*` test directories and
their Windows junctions before adding the repository again; `.gitignore` does not exclude files from Kimi's copy.

Kimi has no DSH `settings.section` Slot, so the same Python configuration code is exposed as
`/programmer-workflow:settings`. The command starts a loopback-only page in a host background task:

```powershell
# <skill> is the skill directory actually loaded by the host
python "<skill>/scripts/companion.py" settings --host kimi --workspace . --open
```

- After `/plugins install`, the running copy lives under `plugins/managed`; let the agent resolve the CLI
  from the loaded skill instead of hardcoding `~/.kimi-code/skills`.
- The page defaults to the startup host and can switch DeepSeek Harness / Kimi Code / CodeBuddy. Every API
  request names a host explicitly; an unknown host is a 400 and never falls back to DSH.
- Values are written to `<host-home>/programmer-workflow/config.json`; a rejected save returns field-level
  errors and never silently replaces the draft with defaults. A successful save is read back and shows its
  actual `configPath`. Server identity includes protocol/host/config-root fingerprint, so a stale fixed-port
  service is never reused; launchers fall back to a correct random-port instance.
- The page only **prepares** migration/rollback scripts. It never executes a migration, rollback or batch file.
- `--port 0` picks a random free port. Stop the background task (or press Ctrl+C); config, memory and
  migration state are kept.

macOS/Linux:

```bash
./install.sh --target agents,claude,kimi --bootstrap
./install.sh --target project --project ~/code/my-app --host generic --bootstrap
```

## Usage

Talk to the agent; you rarely need commands:

- “Remember: this project uses pnpm, not npm.” → a proposed memory with evidence; approve it to activate.
- “Open the Programmer Workflow settings.” → in Kimi/CodeBuddy, runs `/programmer-workflow:settings` and
  prints the local page URL.
- “Give me a plan first.” → `.programmer-workflow/plans/plan.md` / `plan.html`.
- “We tried three times and it still fails.” → stall escalation with concrete options.
- “Add logs and reproduce the 500.” → instrumented run + `TRIAGE.md`.
- “Summarize the architecture and features.” → `docs/Architecture.html`, `docs/Features.html`.
- “The UI prototype has two page orientation settings.” → `Prototype. html` with review/export.

Useful CLI:

```powershell
$CLI = "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py"
python $CLI boot --host dsh --workspace .
python $CLI memory review --host dsh --scope all
python $CLI docs --host dsh --spec docs/spec.json --out docs
python $CLI migrate-plugin status --host dsh --json
```

## Data and privacy

| Data | Default location | Moves with app migration? |
|---|---|---|
| Plugin memory/config | `<host-home>/programmer-workflow` | Stage 1 plugin-data migration |
| Workspace memory | `<workspace>/.programmer-workflow` | No, project data |
| Debug logs | `<workspace>/.programmer-workflow/logs` | No |
| Docs/prototypes | `<workspace>/docs`, `<workspace>/.programmer-workflow/prototypes` | No |
| DSH runtime data | `%USERPROFILE%\.dsh` (`DSH_HOME` override) | Stage 2 runtime-data migration |

Everything stays local by default. The repository contains no runtime memory, credentials or logs.
`PROGRAMMER_WORKFLOW_GLOBAL` / `PROGRAMMER_WORKFLOW_HOME` are explicit overrides and are reported as
external paths outside the default migration.

## Workflow mode

| `workflowMode` | Behavior | Run with |
|---|---|---|
| `plan` (default) | Write a plan and wait for “执行”; no direct project edits | `run --yes` |
| `full-authority` | Routine runs need no per-command approval; destructive ops still confirmed | `run --full-authority` |

`--yes` and `--full-authority` are mutually exclusive. The host's Plan / read-only / sandbox limits always
win. Destructive commands remain blocked in both modes.

## Migration

1. **Plugin data** — only the current host's `programmer-workflow` directory; preflight, backup, SHA-256,
   then a generated launcher.
2. **Runtime data** — sessions, config, caches and credentials; requires a completed/verified stage 1 and a
   migrate + rollback adapter pair.

Both the DSH Settings page and the local page prepare, but never execute, migration scripts. Stage 1
launchers use the real `companion.py` and pass `--host` explicitly; stage 2 launchers pass
`KIMI_MIG_SRC` / `KIMI_MIG_DEST` (or the DSH equivalents) and record `runtime-state.json`. `prepared`
only means the scripts exist; a live link or real on-disk verification is required for `completed`.

Kimi needs a configured tool directory; CodeBuddy/Claude/Cursor/Codex runtime migration is not adapted.
Run only after fully quitting the target editor, and keep `.old` until the new location has been stable
for at least a day. See [docs/Migration.html](docs/Migration.html) and [docs/Reinstall-DSH.md](docs/Reinstall-DSH.md).

## Development

```powershell
python tests\run_tests.py
node --check dsh-plugin\index.js
node --check dsh-plugin\client.js
node --check skills\programmer-workflow\templates\settings.js
python skills\programmer-workflow\scripts\companion.py settings --help
python skills\programmer-workflow\scripts\companion.py docs --host dsh --spec docs\spec.json --check
```

Tests use temporary homes; they never write into real host memory. Regenerate generated HTML from
`docs/spec.json`; do not hand-edit it.

## Version and release

- Current: `v0.2.3` preview; **no GitHub Release or tag yet**.
- Changelog: [CHANGELOG.md](CHANGELOG.md).
- Before a release: all tests green, real-data migration verified, compatibility matrix updated, no personal
  paths or credentials in the tree.
- Report issues with host/version, command, and redacted logs. Never upload memory files or credentials.

## Usage scenario invitation

I would genuinely like to understand how this plugin is used in practice so that real scenarios can guide future development. If you are willing to share, please describe your industry, typical tasks and outcomes in [GitHub Discussions](https://github.com/xukirito/programmer-workflow/discussions), or use the [two-minute scenario template](https://github.com/xukirito/programmer-workflow/issues/new?template=usage-scenario.md).

The template asks only for your field, main features used, one concrete example and possible improvements. Every field is optional. **Sharing is entirely voluntary and never affects your Apache-2.0 rights.**

## Community cases

With the contributor's permission, selected stories may be added to [Community Cases](docs/Community-Cases.md). Nothing is published until the contributor approves the final text, attribution and redaction. Anonymous cases are welcome, and contributors may request edits or removal. This is intended to give contributors visibility and show practical value to newcomers, not to turn feedback into an obligation.

## Open source and commercial use

The project root license is [Apache-2.0](LICENSE). Subject to its terms, you may:

- use the plugin personally, within a team or in commercial projects;
- modify, copy and distribute it, including closed-source derivative distributions;
- include it in a larger system without being required to publish your independent source code.

Typical distribution obligations include providing Apache-2.0, retaining applicable copyright and `NOTICE` notices, and marking modified files. Apache-2.0 includes a patent grant and liability limitations but does not grant trademark rights to project names or logos. Third-party content, including adapted Anthropic document Skills, remains subject to its own licenses and notices.

This readable summary does not replace the [full license](LICENSE) or constitute legal advice. Review your distribution model, third-party components and organizational policies before commercial or production deployment.

## AI assistance and usage disclaimer

The project author provides the feature ideas, requirements and selected design decisions. AI assistance is used in architecture discussions, code, documentation, tests and suggested changes. AI-assisted output can contain errors or omissions; automated tests and semantic reviews cannot guarantee suitability for every environment. Independently review and verify changes, and keep appropriate backups, before production or commercial use, migration, privilege escalation or processing sensitive data.

See [AI-DISCLAIMER.md](AI-DISCLAIMER.md) for the full notice. It does not reduce Apache-2.0 rights or impose an additional usage restriction.

## License

[Apache-2.0](LICENSE) © 2026 Workflow Companion Contributors. See [NOTICE](NOTICE) and `skills/programmer-docs-editor/NOTICE.md` for third-party notices.
