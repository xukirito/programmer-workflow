# Project context — short index, evidence-bound topics

For DSH/Kimi only. The host is never inferred from cwd; pass `--host <dsh|kimi>` to every command. Project context is not rule memory and never overrides the user. It contains code-derived handoff facts; inferred user habits still require the memory approval gate.

## Boot and recall

`boot` reads only `.programmer-workflow/context/INDEX.md` within `projectContextBootCharBudget`, plus stale topic names. Read a topic only when its files, keywords or integration are relevant. A stale topic must be checked against source before use.

Initialize once without scanning the whole repository:

```bash
python "<skill>/scripts/companion.py" context init --host <dsh|kimi> --workspace .
```

The main Agent writes topic specs after reading key evidence. Evidence files must exist. The manifest records size, mtime_ns and SHA-256; boot/check skips hashing when metadata is unchanged, while `context check --full` forces hashes. Missing evidence is always stale. Use kinds `architecture`, `features`, `integration`, `handoff`. Integration topics cover one hardware device, protocol, SDK or API; distinguish project support from physically connected hardware. Never include credentials or private endpoints.

```json
{
  "id": "serial-protocol",
  "kind": "integration",
  "title": "Serial device protocol",
  "summary": "One-line handoff summary",
  "body": "Entry points, versions, lifecycle, errors, tests and unknowns.",
  "evidence": ["src/device.py", "tests/test_device.py"],
  "keywords": ["serial", "device"],
  "confidence": "high"
}
```

```bash
companion.py context upsert --host <dsh|kimi> --workspace . --spec <topic.json>
companion.py context check --host <dsh|kimi> --workspace . [--full]
companion.py context affected --host <dsh|kimi> --workspace . <changed-files...>
```

## After a verified change

1. Run `context affected` with actual changed files.
2. If no topic evidence matches, do not rewrite unrelated summaries.
3. If architecture, features or an integration changed, re-read only affected evidence and upsert those topics after tests pass.
4. Record a short handoff for the completed task. Temporary tickets remain in run state, not global memory.
5. A failed write must leave the prior manifest/topic usable. New sessions verify stale hashes instead of trusting stale prose.

Detailed interactive Architecture/Features HTML remains separate and uses the existing docs renderer.
