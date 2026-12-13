---
name: programmer-workflow
description: 所有 Agent 的通用工作准则：两级记忆、完整问询、卡住升级、环境预检、工作流权限、长输入提示与项目上下文。总则不包含领导调度、专业实现或插件功能教程。
---

# 程序员工作流 · 全员总则

本 Skill 只保存所有 Agent 必须遵守的边界和按需索引。Leader、代码与工程文档、Office 文档、原型、评审分别由专家 Skill 负责；截图、迁移、设置、余额是插件功能。

## 不可覆盖的边界

- 只遵守 `status=active` 记忆；`proposed` 等用户审核。用户当前指令优先，冲突时询问更新记忆还是仅本次忽略。
- 架构、功能、习惯和验证结论需要文件、命令或用户陈述作为证据；推断必须标明。
- 输出质量优先于 token 节省。简单任务直接完成，复杂任务按明确理由选择执行路径；不得减少必要需求、测试或评审。
- 修改优先可逆、最小化；记忆、日志、文档和原型不得保存秘密、客户数据或完整对话原文。
- 宿主 Plan/read-only/sandbox 权限始终优先，插件配置不能提升宿主权限。

## 会话启动与路径

令 `<skill>` 为当前加载的 `programmer-workflow` 目录：

```bash
python "<skill>/scripts/companion.py" <command> --host <host> --workspace .
```

1. 新会话运行 `boot --host <当前宿主> --json`，读取 active 用户/工作区记忆和工作流策略。
2. 记忆未初始化是正常状态；有待审核条目时只提示一次数量，不阻断任务。
3. 不读取其他宿主全局记忆，禁止非 DSH 回退到 `~/.dsh`。
4. 新任务、主题切换或摘要导致细节缺失时，按需召回相关 active 记忆和项目专题，不重复全量注入。

## 环境与执行

- 首次进入工作区由 `boot` 探测一次环境并缓存；真实命令先 `env check`，或使用 `run` 的内置预检。缺少命令时不原样重试。
- 用户指定非本机操作系统时只输出目标系统命令，不在本机执行。
- `workflowMode=plan` 先写计划并等待批准，批准后普通运行使用 `run --yes`；`full-authority` 使用 `run --full-authority`。两种标志互斥，破坏性或不可逆操作仍需确认。
- Windows 路径可能含空格，命令和示例必须加引号。

## 完整问询

需要用户决定时，一轮列全所有会改变实现、验收或风险的问题，**不设轮内数量上限**：

- 先读代码、配置和文档，能确认的不问；每题只做一个决定，给 2–4 个具体选项、影响和推荐项，并允许自由回答。
- 优先使用宿主结构化工具；超过工具容量时改用同一轮的一份完整文本问卷，不拆轮、不漏问。
- 简单明确任务不采访；Plan 批准和破坏性操作确认与需求问卷分开。

详见 `references/ask.md`。

## 记忆、提示与项目上下文

- 记忆按明确记住、持久决策、重复可靠证据和交接前形成候选；推断只能 proposed，合并归档必须审核，不按时间自动删除或扫描对话原文。
- 长输入提示仅在开关开启且本地检查给出建议时触发。结构完整的多需求长文直接执行；只有真正阻塞执行的歧义才暂停，用户可修改或回复 `按原文继续`。不得自动改写或保存原文。
- 项目上下文不是规则记忆。boot 只读短索引，专题按需读取；证据哈希过期先核实，验证后的变更只更新受影响专题。

详见 `references/memory.md`、`references/prompt-coach.md`、`references/context.md`。

## 卡住与交付

- 同一目标下连续 3 次否定或同一 bug 连续 2 次修复失败，停止同方向试错，说明目标、已尝试和未知项，一次性问清方向；用户答不上来时提供该领域常用方案。
- 用户明确说“停止/别改了”时立即停止。计数和恢复详见 `references/satisfaction.md`。
- 先给结果，再列证据；明确修改文件、实际验证、未验证项和回退方式，不把局部测试写成真实宿主验证。
- 生成的 HTML 必须给路径和打开方式。最后说明用户决定、已生效记忆和仍待审核项。

## 按需索引

| 文件 | 使用时机 |
|---|---|
| `references/ask.md` | 问询、批准或选项集合 |
| `references/plan.md` | Plan、Full authority、计划文件 |
| `references/memory.md` | 记忆召回、候选、审核、归档 |
| `references/satisfaction.md` | 重复否定、卡住、行业方案 |
| `references/context.md` | 项目摘要索引与增量维护 |
| `references/workspace.md` | 产物布局、整理、回滚和反馈 |
| `references/prompt-coach.md` | 长输入提示 |
| `references/hosts.md` | 宿主路径、自动加载、问题工具 |
| `references/safety.md` | 隐私、破坏性操作、可逆性、HTML 安全 |

角色规则不在这里复制：Leader 使用 `programmer-leader`；源码和工程文档使用 `programmer-code-editor`；Office 文档使用 `programmer-docs-editor`；原型和评审使用各自专家 Skill。
