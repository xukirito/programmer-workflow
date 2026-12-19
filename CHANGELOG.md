# Changelog

All notable changes to Programmer Workflow. The project is in **v0.2.3 preview** and has **no GitHub
Release or tag yet**; entries below describe the source tree, not a published binary.

## [0.2.3] - 2026-12-19 (preview, source only, unpublished)

### Fixed

- Added a full config-schema fingerprint to Kimi settings health checks, plus real HTTP persistence coverage for
  the newly added memory/workspace/feedback fields. Stale settings instances no longer reuse the old field set.
- Office revisions now create a verified baseline backup at begin; packed merge/comment/add-slide and validator
  auto-repair require explicit output instead of implicit in-place overwrite. Optional Office scripts disclose
  their Python 3.10+ requirement while core remains 3.8+.
- Core engineering invariants always apply, and explicit `design_signals` add the maintainability reference to
  triage and ticket contracts without a line-count classifier or token-based removal.

## [0.2.2] - 2026-12-13 (preview, source only, unpublished)

### Changed

- Added auditable `direct` / `single_delegate` / `run` triage. Single-task explicit model requests no longer
  require a multi-ticket run; Lead always follows the live session and unconfigured routes transparently fall
  back to it without reading `default_model` as the current model.
- Engineering Markdown and Architecture/Features moved into `programmer-code-editor`; `programmer-docs-editor`
  is reserved for Word/Excel/PowerPoint ahead of the phase-two Office backend port.
- Added deterministic memory-protocol nudges and high-confidence prompt coaching. Non-blocking prompt suggestions
  no longer interrupt the task, and manual coaching works at any length without storing the prompt.
- Added CMake-style source/runtime/install layout, dry-run-first `workspace audit/tidy`, hash-checked rollback,
  periodic maintenance notices, and opt-in structured feedback with unknown token usage kept explicit.
- Reduced duplicated session-start instructions and moved general maintainability guidance behind an explicit
  refactor/design trigger; core minimal-diff, contract and regression rules always apply.
- Added the phase-two Office backend: adapted Anthropic DOCX/XLSX/PPTX Skills with retained Apache-2.0
  notices, explicit `office doctor` and dry-run-only preparation, and an A-file state machine that rereads
  current output, edits hidden work, detects concurrent changes, preserves macros and atomically updates A.
- Removed retiring K3/K3-256K aliases from the model guide ahead of their 2026-12-18 retirement.
- Translated all ported DOCX/XLSX/PPTX Skill descriptions and explanatory bodies into Chinese without reducing
  their format, layout, formula or QA rules; added Chinese-first manifest checks for every Skill.
- Standardized the root project and manifests on Apache-2.0, expanded commercial-use guidance, added voluntary
  scenario invitations with a two-minute template and consent-gated community cases, and added bilingual
  AI-assisted development disclaimers.

## [0.2.1] - 2026-12-06 (preview, source only, unpublished)

### Changed

- **Memory lifecycle**: added deterministic `memory recall` for relevant active entries and explicit
  trigger rules for candidate capture, approval, audit and reviewed archive. Inferred habits never become
  active automatically; time alone never archives or deletes memory.
- **Complete questioning and stall semantics**: no per-round question cap. Oversized structured questions
  become one complete text questionnaire. Repeated “wrong direction/not what I wanted” feedback counts as
  a failed substantive attempt, with immediate stop on explicit stop requests and industry-practice options
  when the user cannot define the next step.
- **Skill ownership**: `skills/programmer-workflow/SKILL.md` is now only the universal ruleset. Added
  `programmer-leader`, `programmer-prototype-designer`, and `programmer-reviewer`; moved orchestration,
  debugging, docs, and prototype references into their owning roles. Code expertise now includes logging,
  triage, verification, and rollback. Screenshot/migration/settings/balance remain plugin features rather
  than universal agent rules. Role documentation is Chinese-first while identifiers and protocol markers
  stay executable.
- **Three agent classes**: orchestration now uses only `lead`, `routine`, and `complex` model routes.
  `code/docs/prototype/reviewer` are ticket specializations loaded through Skills, with parallel routine
  and complex executors, same-file serialization, and a complex read-only reviewer. Legacy five-role
  config migrates deterministically and preserves model/skill preferences. Agents are now
  `leader/executor/complex-executor`.
- **Kimi settings persistence**: loopback servers publish non-secret protocol/host/config-root identity;
  stale or mismatched fixed-port services are never reused or killed. Launchers discover or start the
  correct random-port instance. Successful saves are read back, return the actual `configPath`, and keep
  the draft visible on failure. Section navigation now preserves the URL token across reloads.
- **DSH balance and real usage**: the sidebar now has a two-line balance/token card, an accessible
  hover/focus summary, separate official-usage navigation and refresh actions, rail/loading/error states.
  `usage.js` incrementally folds real `assistant/message.usage`, skips inherited events, yields during cold
  scans, reports partial failures, and caches counters only—no prompt/response bodies, credentials, or
  hard-coded cost estimates. The sidebar now mounts its own stylesheet and theme-variable scope.
- **Model-route guidance and code craft**: all three agent-class inputs now show host-specific examples
  and explain when to leave Lead blank or choose a stronger complex route. A linked model-name guide
  maps Kimi display names to valid aliases and shows DSH provider/model/effort examples without inventing
  unverified aliases such as K2.8 Preview. The code expert also records
  maintainability rules: deterministic single-direction transforms borrow functional composition,
  low-level memory/storage paths keep explicit ownership and simple pointer/resource calls, and existing
  readable code is never rewritten merely to satisfy a paradigm.

## [0.1.1] - 2026-11-07 (preview, source only)

### Added

- **Workspace environment preflight**: `env probe` detects the local OS, shell, GUI, installed
  commands and capture/clipboard tools once, caches `.programmer-workflow/environment.json`, and writes one
  active workspace `environment` memory entry. `boot` reuses the cache and prints one compact line;
  `run` checks the executable before consent/spawn and reports installed alternatives instead of
  retrying a missing command. `run --target-os` / `env check --target-os` refuse to execute a command
  for a different OS.
- **Screenshot / model vision / clipboard**: `companion.py screenshot`, DSH `/screenshot` and
  Kimi `/截图` capture and copy a PNG; the Agent reads text with the model's vision capability,
  never Windows OCR or Tesseract. Windows uses UTF-8 BOM + UTF-8 stream output, and a missing
  named window now fails instead of silently capturing the whole screen. `screenshotEnabled`
  remains in both settings surfaces; every capture still needs consent.
- **DSH balance chip**: `sidebar.footer.action` shows the current account balance above the account
  bar. `GET /programmer-workflow/balance` calls `deepseekAccount.getBalance`, caches for 30 seconds,
  never returns credentials, and pauses polling while the page is hidden. `balanceDisplay` and
  `balanceRefreshSeconds` (15–600) are editable in Settings.
- **DSH default install**: the repository root is now a normal DSH package
  (`dsh-plugin-programmer-workflow`) with `dsh.bundle.patch`, `dsh.client`, `exports` and `files`.
  `dsh plugin --profile web add github:xukirito/programmer-workflow` installs without a prior Skill
  copy; Host startup copies the bundled Skill to `<DSH_HOME>/skills/programmer-workflow` when absent.
- **Kimi quick settings**: Windows users double-click the packaged `Open-Settings.vbs`; it reuses the
  loopback `/quick` service or starts a hidden local server, with no command entry or model turn.
  Kimi custom-plugin details may not render homepage links, so the VBS launcher—not the manifest link—is
  the documented click entry. `/programmer-workflow:settings` remains a fallback.
- Settings pages (DSH React and local HTML) gained the screenshot switch; DSH also gained balance
  display/refresh controls. `docs/spec.json` and the generated Architecture/Features pages were
  updated for the new modules and flows.

### Changed

- Package/CLI version is `0.1.1`; the DSH package name is `dsh-plugin-programmer-workflow` (was the
  local-only `@local/programmer-workflow`).
- `boot` filters the environment cache entry out of the rendered memory block to avoid duplicating the
  compact environment line.
- README, `dsh-plugin/README.md`, `docs/Install.html`, `SKILL.md`, `SYSTEM.md` and the Kimi manifest
  document the new install path and tools.

### Known limitations (0.1.1)

- Windows Chinese window enumeration and UTF-8 streaming were verified; model transcription requires
  an Agent image-reading turn. DSH's direct command cannot itself invoke the model. Linux capture paths
  are implemented but not exercised on a graphical Linux session in this environment.

- The npm package `dsh-plugin-programmer-workflow` is not published yet, so typing that bare name in
  DSH's **Add plugin** dialog returns 404. Use the GitHub address/local root until
  `npm publish --access public` is run; after that the name-only GUI flow works.
- The Kimi quick-settings server depends on a Python executable on PATH and a surviving SessionStart
  hook process; if the port is occupied or the process is recycled, use
  `/programmer-workflow:settings`.
- `dsh plugin remove @local/programmer-workflow` can report `bundle-in-use` if the old bundle is still
  in the profile's `bundles` list; remove the old dependency manually in the profile after backing it up.
- Migration verification limits from 0.1.0 still apply.

## [0.2.0] - 2026-11-29 (preview, source only, unpublished)

> 中文更新说明：[docs/Release-Notes-0.2.0.md](docs/Release-Notes-0.2.0.md)

### Fixed

- Review follow-up: UTF-8 subprocess stdin/stdout, DSH child-agent prompt-coach exclusion and short-prompt preflight, explicit host in every worker command, failed-dependency blocking, auditable abandon/reopen, same-file hash-chain review, discoverable stale locks, evidence metadata fast checks and missing-evidence detection.
- Model defaults are operational: code/docs routes populate tickets, complex work can use escalation, reviewer routes can be verified, and boot exposes orchestration/context policy plus Lead-route warnings. Lead remains the host-selected PM model rather than a falsely claimed automatic Kimi switch.
- **Orchestration default and complex-request guidance**: `agentOrchestrationMode` defaults to `adaptive` and the “启用 Agent 编排” switch is on by default. `off` is still honored: for complex/separable work the Lead must tell the user it can be enabled, state concrete pros/cons, and wait for the decision instead of enabling it silently or editing `config.json`. `adaptive` discloses the choice in one line before orchestrating; `always` keeps complex work orchestrated without re-asking (simple tasks still stay single-Agent). Boot policy and both settings surfaces now carry the same trade-off text.
- Project-level installs include both experts; Kimi explicitly declares `agents/`; tests auto-detect Node and restricted shell startup skips cleanly.
- Kimi's Windows settings launcher now tries `py -3`, `python` and `python3`, waits for the loopback service,
  and reports startup/browser failures instead of silently exiting. Added `Open-Settings.cmd` and
  `Open-Settings.sh` foreground launchers with existing-server reuse and visible diagnostics.
- `orchestration locks --clear` now requires `--run`, clears only owner files/`locks.active` records that belong to that run, refuses while a ticket is active, and never changes run/ticket status; it no longer reuses run-level `abandon`. The original crash (`None` entering `RUN_ID.match`) is a regression test.
- Worker results must report exactly the ticket `write_files` set: a missing, extra or empty `actual_files` report is rejected, so every write path has base/final hash evidence and a later review catches drift. Old results with subset coverage are refused at review time as well.
- `abandon` is a no-op when the run has no non-terminal ticket and refuses `delivered`/`ready_for_review` runs instead of erasing a completed delivery. Ticket-level abandon only removes locks whose owner matches the abandoned ticket; a pending ticket sharing a file leaves a live worker's lock, `status.active_locks`, `orchestration locks` and `next_action` consistent.
- `reopen` is bounded by an independent run `rework_count` (one per reopen). The audit-only `review_round` is no longer used as the budget and is never reset; an exhausted budget blocks the run and refuses further reopen, closing the blocked → reopen → needs_changes → blocked loop.
- Lead route validation moved to settings save time and runtime boot/status warnings. A bad Lead preference (provider without model, or an unpaired DSH route) no longer fails every `orchestration init`; Worker/Reviewer/escalation routes stay strict. Kimi's meaningless provider field is disabled in both settings surfaces and Kimi Lead uses a `secondary_model` alias.
- DSH Host integer validation now uses the same per-field min/max ranges as the Python settings page and returns the field name plus allowed range instead of silently clamping (`agentOrchestrationMaxWorkers: 99` is a 400, boundary values save).
- DSH prompt-coach tests no longer depend on a sandbox-allowed subprocess: the decision runner is injectable for assertions, a spawn capability probe (EPERM-safe) gates only the real-process checks with an explicit `SKIP:` reason, and `tests/run_tests.py` supports `WC_SKIP_NODE=1` / `WC_NODE=none` plus a one-time warning when Node is below `package.json` `engines`.
- `test_post_body_rules` waits for a bounded, idempotent status readiness probe before POSTing and asserts the oversized body still returns a readable 400; POSTs are never blindly retried.

### Added

- **Adaptive DSH/Kimi orchestration**: the main Lead dispatches bounded code/document expert tickets,
  supports configurable native model routes and performs one evidence-gated semantic review. Ordered
  same-file logical mutexes, all-or-nothing multi-file acquisition and hash checks prevent stale parallel
  overwrites; final regression/integration checks remain mandatory.
- **Two execution expert Skills**: `programmer-code-editor` and `programmer-docs-editor`, plus Kimi
  worker/reviewer agent roles and DSH bundled-skill installation. Other expert roles remain future extensions.
- **Layered memory and project context**: configurable boot budgets, reviewed `memory audit/compact`,
  and evidence-hashed architecture/feature/integration topics with a short startup index and incremental updates.
- **Opt-in long-prompt coaching**: shared deterministic checks, Kimi `UserPromptSubmit` and native DSH
  `agent/pre-step` integration. The user owns any rewrite; raw prompts are not persisted.
- Kimi Code configuration surface: `/programmer-workflow:settings` starts
  `companion.py settings --host kimi --workspace . --open`, which serves a token-protected page on
  `127.0.0.1` and reads/writes the host's own `<host-home>/programmer-workflow/config.json`.
  The Kimi manifest now declares `agents: ./agents/` and the `UserPromptSubmit` prompt-coach hook in
  addition to `SessionStart`; it still adds no `settings`, `configFile`, `apps` or `inject` fields, and
  the page does not load `dsh-plugin/client.js` or React.
- `scripts/lib/config.py`: strict field validation, lock + read + merge + validate + atomic write,
  host isolation, host-aware Lead-route validation, and reset that only rewrites the current host's
  config while leaving memory intact.
- `scripts/lib/settings.py` plus `templates/settings.{html,css,js}`: grouped settings UI (plugin data,
  workspace paths, memory, workflow/debug, docs/prototype, two-stage migration), explicit host switch,
  unsaved-change feedback, field-level errors, light/dark tokens, responsive layout and keyboard/ARIA
  support. The page only prepares migration/rollback scripts.
- Stage 1 launcher generation in Python (`run-stage1-plugin.cmd` / `run-stage1-rollback-plugin.cmd`) and
  a testable Python implementation of the stage 2 rules (`KIMI_MIG_SRC` / `KIMI_MIG_DEST`, paired adapter,
  nested-target check, `runtime-state.json`).
- Managed-plugin CLI resolution: a running `scripts/companion.py` may serve stage 1 only for the host
  that started it; the Kimi managed copy is never reused as DSH/CodeBuddy's CLI.
- Tests: `tests/test_settings.py` (config round-trips, host isolation, strict validation, token/HTTP
  rules, static whitelist, body limit, readiness, `boot --json`), plus `test_hosts.py`, `test_migration.py`,
  `test_orchestration.py` and `test_manifests.py` coverage for managed CLI scope, launchers, lock
  maintenance, evidence completeness, rework caps, cross-host DSH memory rejection and the settings surface.

### Changed

- **Host isolation policy is now explicit**: non-DSH hosts do not discover or import DSH memory
  (`<DSH_HOME>/programmer-workflow`), and a manual `--source` path cannot bypass the rule. The old files
  remain untouched. README/README.en, the settings/migration notes and the JS/Python guards share the
  same `hostHome('dsh')`/`DSH_HOME` and `PROGRAMMER_WORKFLOW_LEGACY_HOME` resolution. Only the
  pre-isolation shared root `~/.workflow-companion` remains a one-time, explicit import. There is no
  `--allow-cross-host` switch; movement requires export and human review inside DSH.
- README / README.en compatibility matrices and configuration entry points now describe the Kimi local
  settings page and the DSH-only Lead/provider semantics; `SKILL.md`, `references/hosts.md`,
  `references/orchestration.md`, `AGENTS.md` and `docs/spec.json` were regenerated.
- `docs/Architecture.html` and `docs/Features.html` are regenerated from the updated spec; the generated
  HTML is not edited by hand.
- Package/CLI version unified to **0.2.0** in `VERSION`, `package.json`, `dsh-plugin/package.json`,
  `kimi.plugin.json`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, the Host
  `VERSION` constant and the Python CLI/config constants. The previous source tree still said `0.1.1`
  while the installed Kimi managed copy already reported `0.2.0`; this release does not downgrade it.
  No tag, npm publish or GitHub Release is created here.

### Known limitations (0.2.0)

- The local page was verified with Edge/Chromium against a disposable loopback server at 1440×900,
  1024×768, 768×1024 and 390×844 in light/dark mode. The Kimi managed-plugin path is covered by unit
  tests and CLI resolution, not by a live Kimi install.
- **Real Kimi session verification is pending.** `agents` discovery/calls for `code-worker`,
  `docs-worker` and `reviewer`, Agent frontmatter without `model`, and the `UserPromptSubmit` hook under
  Chinese input / `按原文继续` / no-raw-prompt-storage were **not** executed in a real Kimi session in this
  round. The manifest/agent static checks pass, but they do not prove loader discovery. A manual checklist
  is appended to `docs/Review-Report-2026-11-22-round2.md`; do not claim these as verified.
- **Real DSH main-session prompt-coach injection is pending.** The decision logic, subagent exclusion and
  injection shape are covered by `tests/host_plugin_test.mjs` with an injected runner. Where the terminal
  forbids piped stdio (the DSH sandbox used here returns `spawn EPERM`), the real Python spawn and UTF-8
  stream checks print `SKIP:` and do not run; they must be re-run from an ordinary terminal to count as
  real-host evidence. Settings save → `boot` persistence is covered for the DSH and Kimi config files.
- Copy success feedback is covered by a stubbed clipboard in the CDP run. Headless Edge denied real
  clipboard access, so the manual-copy fallback was exercised; a real browser copy was not verified.
- Real migration/rollback was not executed against user data; only temporary-directory and contract tests.

### Planned before the first release

- Verify stage 1 / stage 2 migration against real DSH and Kimi data, then update the support matrix.
- Re-check the DSH Client bundle contract against the current DSH release.
- Add end-to-end checks for CodeBuddy, Claude Code, Cursor and Codex host discovery.
- Decide whether an installable archive (skill only / DSH bundle) is worth shipping.

## [0.1.0] - 2026-10-31 (preview, source only)

First public source preview. This is the repository version that was previously developed as an internal
`0.1.1` tree; the public preview is renumbered to `0.1.0` and is not a stable API.

### Added

- Portable Agent Skill with `SKILL.md`, references, commands and a Python standard-library CLI
  (`boot`, `memory`, `scan`, `map`, `env`, `stall`, `run`, `plan`, `triage`, `docs`, `prototype`,
  `migrate-plugin`, `doctor`).
- Approval-gated user/workspace memory with `proposed` / `active` / `rejected` states and per-host roots.
- `workflowMode` (`plan` / `full-authority`), plan Markdown/HTML rendering and a run wrapper with consent,
  timeout and log capture.
- Stall escalation to industry practice / instrumented debugging / re-interpretation / scope reduction.
- Offline `Architecture.html` and `Features.html` with filtering, a module graph and review export.
- Offline `Prototype.html` with multiple directions, viewport preview and review export.
- DSH Host/Client bundle: **Settings → Programmer Workflow**, per-host config/status, workspace paths,
  memory switches, migration controls and a `migration.html` tutorial.
- Two-stage migration: plugin data (stage 1) and editor runtime data (stage 2), with SHA-256 inventory,
  independent backups, target-bound launchers and paired rollback scripts for DSH.
- Windows `install.ps1` and macOS/Linux `install.sh`, managed bootstrap blocks, Kimi and Claude manifests.
- Tests for manifests, hosts, memory, migration, docs/prototypes, the DSH client contract and installer
  dry runs.

### Changed

- Public preview renumbered to `0.1.0`; version fields are read from `VERSION` in the manifest test.
- Removed machine-specific default migration targets and the Kimi legacy tool path from the shipped code.
- README rewritten for source download/install, with an explicit compatibility matrix and honest
  verification caveats; English README added.
- Test fixtures use generic example paths instead of a real user profile.

### Known limitations

- Real-host migration has **not** been executed by this plugin; coverage is temporary-directory and
  contract tests only.
- CodeBuddy / Claude / Cursor / Codex runtime migration is not adapted.
- Kimi runtime migration requires a user-supplied tool directory containing both migrate and rollback
  scripts; custom `KIMI_HOME` additionally requires the adapter to honor `KIMI_MIG_SRC`.
- Nested junctions are only partially supported (same target root); cross-root manifest rebuilds are
  refused.
- DSH Client bundle loading is pinned to the tested `0.2.1-rc.5` behavior; DSH upgrades may require a
  bundle reinstall or code update.
- The DSH desktop app is currently distributed for Windows; skill installs work on macOS/Linux, but the
  DSH settings page has not been validated there.

### Security

- No secrets, runtime memory, credentials or logs are part of the repository.
- The plugin never uploads data; all state is local by default.
- Destructive commands are blocked in both workflow modes; `--allow-destructive` requires explicit
  confirmation.
