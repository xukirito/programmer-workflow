# 长输入提示 · 高置信度检查，非阻塞建议不打断

自动提示默认关闭。`promptCoachEnabled=true` 时，本地检查目标、上下文、范围、约束、验收和输出；`promptCoachCharThreshold` 只是最低采样门槛，长度本身不是缺陷。

- 结构清楚的多需求长文、代码、日志、diff、slash 命令和 `按原文继续` 直接跳过。
- 多需求但边界不清时建议整理成清单，保留全部需求，不要求压缩。
- 重复或主题混杂只指出具体重复/冲突，不评价“废话太多”。
- `blocking=true` 仅用于目标不清或高风险操作缺少范围/约束：暂停原任务，最多展示三条建议，请用户修改或回复 `按原文继续`。
- 非阻塞建议不暂停原任务，最多简短提示后继续。
- `/programmer-workflow:prompt-coach` 或 `prompt-coach --manual` 可检查任意长度，即使自动提示关闭。
- 不自动改写，不保存原始输入，不扫描对话历史。

Kimi 使用 `UserPromptSubmit`，DSH 使用 `agent/pre-step`；hook 失败 fail-open。未来若增加自动优化，必须展示 diff、使用明确模型路由，并在应用前再次确认。
