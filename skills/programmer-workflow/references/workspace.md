# 工作区产物 · Source / Runtime / Install

机器可读布局：`workspace-layout.json`。

- Source：手写 Skill、脚本、模板和 spec，纳入版本管理。
- Runtime：`.programmer-workflow/` 下 plans、logs、runs、triages、cache、screenshots、prototypes、office、feedback、maintenance。
- Install：`dist/`、`.agents/` 和宿主 managed 副本，只由安装器管理。
- 发布用生成文档保留 `docs/Architecture.html`、`docs/Features.html` 和现有评审合同。

```bash
python "<skill>/scripts/companion.py" workspace audit --host <host> --workspace .
python "<skill>/scripts/companion.py" workspace tidy --host <host> --workspace .
python "<skill>/scripts/companion.py" workspace tidy --host <host> --workspace . --apply --yes
python "<skill>/scripts/companion.py" workspace rollback --host <host> --workspace . --manifest .programmer-workflow/maintenance/<manifest>.json --yes
```

`tidy` 默认 dry-run，只移动带插件生成标记的旧根目录计划、原型和调试日志。同名但无法确认来源的文件、目标冲突、活动 run、记忆和未知用户文件不移动。apply 记录源/目标和哈希；rollback 拒绝覆盖已变化文件。

boot 默认每 7 天检查一次，只有发现候选、孤儿锁或过期缓存才提醒。不会自动删除或启动后台定时任务。

反馈默认关闭。`feedbackEnabled=true` 后，`feedback record/summary/export` 只处理结构化路径、路由和检查计数，不记录 prompt、命令参数或完整路径；token 缺失时为 unknown。
