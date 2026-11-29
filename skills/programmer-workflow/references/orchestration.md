# Adaptive orchestration — Lead, two experts, bounded review

Applies only to DSH and Kimi Code. `agentOrchestrationMode` defaults to `adaptive`: simple tasks stay single-Agent and genuinely separable complex work may orchestrate. `always` means complex work always uses orchestration without the per-task worth-it decision (simple tasks still stay direct); `off` disables this protocol. Every mode still honors Plan/read-only permissions. The host is never inferred from cwd: every CLI command and worker ticket must carry `--host <dsh|kimi>` / `host`.

## Lead decision

The current main Agent is the Lead and the only user-facing role. Read the boot orchestration mode and configured defaults. Do not spawn a separate Router. Handle a clear single-file/low-coupling task directly with its normal checks.

### When orchestration is off

`off` is honored: do not create tickets, do not enable the mode yourself, and do not edit `config.json` by hand. If the request is complex by these signals — multiple independent code/document workstreams, disjoint write sets that could run in parallel, a high-risk cross-module change, ambiguous contracts that need an isolated review, or work where a failed step must not block unrelated steps — tell the user briefly that orchestration is off and can be enabled. Then give the concrete trade-offs and wait for the decision:

- **Pros**: isolated expert contexts (the Lead conversation stays small); parallel work on disjoint files; ordered same-file locks plus base/final hash evidence; one read-only evidence-gated review; failed dependencies block only downstream work; bounded rework and recoverable state.
- **Cons**: more model calls, latency and token cost; extra coordination, route/skill setup and integration work; a semantic review round and possible rework; overkill for a small or tightly coupled change.

If the user declines, finish the task single-Agent with the normal checks. If they accept, ask them to enable it in Settings (DSH **设置 → 程序员工作流** or Kimi `/programmer-workflow:settings`), then start a new run. Do not raise this for simple/low-coupling work.

### When orchestration is adaptive or always

In `adaptive`, for a complex request that you will orchestrate, state the choice in one brief sentence (including that it can be switched off) before starting. In `always`, do not ask again for complex work. Plan mode still requires its normal approval before worker edits.

### Run shape

Complex flow:

1. Clarify goal, scope, must-keep behavior, non-goals and acceptance evidence.
2. Create an ordered run spec. Ticket order determines same-file write order; disjoint write sets may run in parallel.
3. In Plan mode, obtain the user's approval before any worker edits.
4. Verify configured skills and model routes once per run. Missing explicit routes fail visibly; never silently substitute a parent route.
5. Dispatch ready tickets. Only `code-worker` / `programmer-code-editor` and `docs-worker` / `programmer-docs-editor` are execution experts in this version.
6. Record concise results and verification. Run integration checks once at the Lead boundary.
7. Only after every ticket has passing mechanical evidence, call the read-only Reviewer once. PASS is final; NEEDS_CHANGES creates a bounded in-scope correction. Escalate unresolved or twice-failing mechanical work once, then stop for the user.
8. Update affected project-context summaries after verification and report memory decisions without auto-approving proposals.

## Run spec

```json
{
  "title": "short title",
  "goal": "observable outcome",
  "must_keep": ["existing behavior"],
  "must_not": ["out-of-scope change"],
  "tickets": [
    {
      "ticket_id": "code-api",
      "role": "code",
      "goal": "one bounded change",
      "read_files": ["src/api.py", "tests/test_api.py"],
      "write_files": ["src/api.py"],
      "must_keep": ["existing response schema"],
      "checks": ["python tests/test_api.py"],
      "done_when": ["new case passes and old responses are unchanged"]
    }
  ]
}
```

Initialize:

```bash
python "<skill>/scripts/companion.py" orchestration init --host <dsh|kimi> --workspace . --spec .programmer-workflow/run-spec.json
```

The initializer derives same-file `write_dependencies` from ticket order. A later same-file ticket cannot become ready until the earlier result is `completed`. Failed dependencies block later writes instead of compounding conflicts.

## Same-file mutex

Workers acquire all write files through one atomic command. Canonical paths are sorted to prevent lock-order deadlocks. Owner state is coordinated with the workspace `FileLock` (`msvcrt` on Windows, `fcntl` on POSIX), while the logical owner remains held across the worker's tool calls.

- Re-read after acquire; never apply an old whole-file snapshot.
- `observe` returns current hashes for the handoff.
- Lead records the result, which releases the lock and advances completed queues.
- Recovery requires confirmation that the worker stopped; never steal a live writer's lock.
- Hash mismatches and out-of-scope reported files stop the flow. Locks do not replace semantic conflict review or regression tests.

Commands:

```bash
companion.py orchestration status --host <dsh|kimi> --workspace . --run <run-id>
companion.py orchestration acquire --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id>
companion.py orchestration observe --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id>
companion.py orchestration result --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id> --spec <result.json>
companion.py orchestration review --host <dsh|kimi> --workspace . --run <run-id> --spec <review.json>
companion.py orchestration recover --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id> --confirm-stopped
companion.py orchestration reopen --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id>
companion.py orchestration abandon --host <dsh|kimi> --workspace . --run <run-id> [--ticket <ticket-id>] --reason <reason> --confirm-stopped
companion.py orchestration locks --host <dsh|kimi> --workspace . [--run <run-id>]
companion.py orchestration locks --host <dsh|kimi> --workspace . --run <run-id> --clear
companion.py orchestration escalate --host <dsh|kimi> --workspace . --run <run-id> --ticket <ticket-id>
```

## Result evidence

The Lead (not the worker) records the result after the worker returns. `actual_files` must list **every** ticket `write_files` entry exactly; the local command rejects missing, extra or empty reports, because every write path needs base/final hash evidence:

```json
{
  "status": "completed",
  "summary": "one bounded change",
  "actual_files": ["src/api.py"],
  "checks": [
    { "command": "python tests/test_api.py", "status": "pass" }
  ]
}
```

## Locks, recovery and abandon

The three maintenance entry points have different jobs; do not substitute one for another.

- `locks` is read-only and lists owner files (`path`, `run_id`, `ticket_id`, `acquired_at`). `--run` filters the list.
- `locks --clear` **only clears locks** and requires `--run`. It deletes owner files and `locks.active` entries whose
  `owner.run_id` and `owner.ticket_id` belong to that run, then stops. It does not change run status, ticket status,
  write queues or review history. It refuses while any ticket of that run is `active`: a live worker turn always has an
  active ticket, so first `recover --confirm-stopped` (worker really stopped) or `abandon --confirm-stopped`.
  `--clear` has no `--confirm-stopped` flag; the active-ticket refusal is its safety gate.
- `recover --confirm-stopped` is for a worker that stopped/crashed while still holding an `active` ticket. Only pass
  `--confirm-stopped` after confirming the process is gone; it marks the ticket `unresolved` and releases its locks.
- `abandon --confirm-stopped` stops work. The flag is required. Run-level abandon refuses `delivered` and
  `ready_for_review` runs (create a new run instead) and is a no-op when every ticket is already terminal. Ticket-level
  abandon releases only locks owned by the abandoned ticket; a pending ticket that merely shares a file must not clear
  the live ticket's lock record.

Failed/unresolved dependencies propagate `blocked` to downstream tickets. Do not edit a blocked ticket: reopen the failed ticket to retry through the same lock/evidence flow, or abandon with confirmation. Every `result` must report exactly the ticket's `write_files` set (missing, extra or reordered-with-missing entries are rejected) so every write path has base/final hash evidence. Review recomputes result hashes and rejects drift. A delivered run cannot be reviewed again without reopening. `reopen` is bounded by the independent run `rework_count` (incremented per reopen), not by the audit-only `review_round`; when the budget in `agentOrchestrationMaxReworkRounds` is exhausted, reopen is refused and the run needs a user decision.

## Model routing

- Kimi: configure existing `[models]` aliases in `[secondary_model]`; with multiple pool entries pass the selected alias to `Agent(model=...)`. Agent-file `model` frontmatter is not supported. The `provider` field has no meaning on Kimi (the settings page disables it); put the alias in `model`.
- DSH: use fresh `spawn`; explicit provider/model are paired, with optional `reasoning_effort`. Check `list_subagent_models` and backend `agentOptions` once per run. ACP/Codex/Claude Code routes are outside this native mechanism.
- Lead always uses the host's current main model. The configured lead route is a user preference for display/comparison only: it does not auto-dispatch work or switch the main model, and an invalid lead route is a boot/status warning rather than an `orchestration init` failure. Worker, reviewer and escalation routes remain strict. Compare `orchestration route --role lead` with the host before starting; ask the user to switch when they differ.
- Blank worker/reviewer routes explicitly mean inherit; a nonblank invalid route is an error. Blank code/docs routes are populated into tickets at init, so the worker does not need to guess.
- Lead chooses only `routine` or `complex`: routine is bounded implementation with known interfaces; complex involves architecture, high risk, ambiguous contracts or repeated execution failure. `complex` code/docs tickets use the configured `escalation` model when present, otherwise their own default. The model cannot invent routes outside this mapping.

```bash
companion.py orchestration route --host <dsh|kimi> --workspace . --role code --difficulty routine
companion.py orchestration route --host <dsh|kimi> --workspace . --role code --difficulty complex
companion.py orchestration route --host <dsh|kimi> --workspace . --role reviewer
```

When reviewer config names a model, the review record must include the actual `model_route` and it must match. `projectContextAutoUpdate` is exposed in boot: after verified changes run `context affected` and update only matches; when off, leave summaries unchanged and report stale topics instead.

Do not include full parent conversation, complete project memory or unrelated summaries in a worker prompt. Return only the compact worker contract, not full transcripts.
