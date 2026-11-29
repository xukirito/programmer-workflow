# Prompt coach — local hints, user-owned rewrite

Disabled by default. When `promptCoachEnabled=true`, prompts at or above `promptCoachCharThreshold` are checked locally for goal, context, scope, constraints, acceptance and expected output. Length alone is not a defect: a structured, sufficiently complete long request passes without interruption.

Slash commands, mostly code/log input and `按原文继续` are skipped. No raw prompt is written to memory, logs or disk.

If hints are needed, the host adds them to the same turn. The Lead must not start the original task yet: show at most three concrete suggestions in the user's language, then ask the user to revise or reply `按原文继续`. Do not produce an automatic rewrite.

Kimi uses `UserPromptSubmit`; DSH uses native `agent/pre-step`. DSH is not hard-blocked because its reject decision has no user-visible reason. Hooks fail open.

Future automatic optimization is a separate feature: it must preserve the original, show a diff, use an explicitly configured model route and require user confirmation.
