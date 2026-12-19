# Third-party notices · Anthropic document Skills

The directories `formats/docx`, `formats/xlsx`, and `formats/pptx` contain modified copies of Anthropic's document creation and editing Skills.

- Upstream: https://github.com/anthropics/skills
- Imported commit: `c82f95bc9d46711013adb11f692bcd915f559ce0`
- License: Apache License 2.0; the original `LICENSE.txt` is retained in each format directory.
- Upstream copyright and attribution notices are preserved. No Anthropic trademark or endorsement is implied.

Local modifications:

- Relocated the three self-contained Skills under `programmer-docs-editor/formats/` and translated all explanatory Skill bodies into Chinese while preserving code, commands and format identifiers.
- Replaced assumptions that packages are preinstalled or may be installed automatically with explicit `office doctor` and user-approved preparation.
- Added host/backend routing, workspace path boundaries, dependency preparation plans, and the A-file revision state machine in the parent Skill and Programmer Workflow CLI.
- Added baseline backups, concurrent-hash checks, and Python 3.10+ runtime disclosure; packed merge/comment/add-slide and validator auto-repair now require explicit output instead of implicit in-place overwrite.
- Kept format-specific scripts, schemas, validation guidance, and their original license files alongside the adapted instructions.

These files are third-party optional Office runtime support. The core Programmer Workflow CLI and memory/orchestration paths remain Python-standard-library only.
