---
description: 审计工作区产物并生成可回退整理计划
---

按 `programmer-workflow/references/workspace.md` 处理。

先运行 `companion.py workspace audit --host <当前宿主> --workspace .` 和默认 dry-run 的 `workspace tidy`，向用户说明候选、跳过项和回退方式。没有用户明确批准不得添加 `--apply --yes`，不得删除未知文件、活动 run、记忆或用户文档。
