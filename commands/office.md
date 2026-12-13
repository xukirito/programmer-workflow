---
description: 诊断 Office 后端并按同一 A 文件迭代 Word、Excel、PowerPoint
---

按 `programmer-docs-editor` 处理 Word、Excel、PowerPoint。先运行 `companion.py office doctor --host <当前宿主> --workspace .`；`office prepare` 只展示 dry-run，未经用户明确批准不得安装依赖。

使用 `office begin` 获取最新基线和隐藏 work，按格式 Skill 修改并验证后用 `office finish` 原子更新 A。后续默认继续同一 A；只有用户明确另存/新版本时才使用 `new_version`。不得把结构通过冒充视觉或公式验证。
