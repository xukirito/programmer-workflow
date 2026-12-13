# Programmer Workflow 0.2.2 更新说明

- 版本：**0.2.2**
- 状态：源码待推送；**未创建 Git tag，未发布 npm 包，也未创建 GitHub Release**
- 适用宿主：DeepSeek Harness（DSH）、Kimi Code、CodeBuddy、Claude Code、Cursor、Codex、通用项目
- 中文说明对应源码目录中的 `VERSION`、`package.json`、`dsh-plugin/package.json`、`kimi.plugin.json`、`.claude-plugin/*` 与 CLI/Host 常量

## 一、本次更新概览

0.2.2 是一次编排分流、职责边界与办公文档能力的优化版本，同时补齐开源许可与社区边界：

1. **可审计的任务分流**：新增 `direct / single_delegate / run` 三种分流。单任务显式指定模型不再
   需要多工单 run；Lead 始终跟随当前会话，未配置路由时透明回退，不把 `default_model` 当作当前模型。
2. **文档职责调整**：工程 Markdown 与 Architecture/Features 归入 `programmer-code-editor`；
   `programmer-docs-editor` 专注 Word/Excel/PowerPoint，为二期 Office 后端做准备。
3. **记忆与话术提示**：新增确定性记忆协议提醒与高置信度话术建议；非阻塞建议不再打断任务，
   手动话术提示任意长度可用且不保存原文。
4. **工作区整理**：CMake 风格源码/运行时/安装目录布局，先 dry-run 的 `workspace audit/tidy`，
   哈希校验回滚、周期性维护提醒、可选结构化反馈（未知 token 用量保持显式标记）。
5. **规则精简**：减少会话启动重复指令；通用可维护性建议仅在显式重构/设计触发时加载，最小修改、
   契约与回归规则始终生效。
6. **Office 后端（二期）**：引入适配的 Anthropic DOCX/XLSX/PPTX Skills（保留 Apache-2.0 声明），
   `office doctor` 与仅 dry-run 的准备命令，以及 A 文件状态机（重读当前输出、隐藏工作副本、并发
   变更检测、保留宏、原子更新 A）。全部描述与正文已中文化，并新增全 Skill 中文化检查。
7. **许可与社区边界**：根项目与 manifest 统一为 Apache-2.0，补充商用说明、自愿场景征集模板、
   需明确同意才收录的社区案例，以及中英双语 AI 辅助开发声明。
8. **模型指引清理**：移除即将于 2026-12-18 退役的 K3 / K3-256K 别名。

## 二、升级注意

- 旧配置在加载时按既有迁移规则处理；Office 可选依赖不会自动安装，请先运行 `office doctor` 查看缺失项。
- 本版本未创建 Git tag、未 npm publish、未创建 GitHub Release。
