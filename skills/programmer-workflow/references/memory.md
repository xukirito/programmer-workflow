# 两级记忆 · 召回、候选、审核与归档

宿主原生记忆由宿主自行学习；插件用户记忆只保存用户审核过、需要稳定携带的短规则，插件工作区记忆保存项目事实和决策。多步流程进入 Skill，必须确定执行的行为使用 hook/测试。默认不双向同步宿主记忆，避免多处维护同一规则。

记忆分为当前宿主的用户（全局）记忆和工作区记忆。每级包含 `memory.json`、可读的 `MEMORY.md` 和写锁；只有 `active` 是行为规则，`proposed` 等待用户，`rejected/archived` 只保留审计。

## 作用域与隔离

| Scope | 位置 | 内容 |
|---|---|---|
| User | 当前宿主 `<host-home>/programmer-workflow/memory` | 沟通、语言、工具偏好、跨项目规则 |
| Workspace | `<workspace>/.programmer-workflow/`（可配置） | 项目约定、环境事实、架构决策、项目命令 |

宿主根由 `--host` / `PROGRAMMER_WORKFLOW_HOST` 选择。禁止非 DSH 回退到 `~/.dsh`，禁止跨宿主发现或导入 DSH 记忆。工作区记忆属于项目，不随应用/插件迁移。

`PROGRAMMER_WORKFLOW_GLOBAL` 是当前宿主的插件根 override；`PROGRAMMER_WORKFLOW_HOME` 是精确记忆目录 override。写全局记忆失败时不得静默降级到工作区，应说明授权或 override 选项。

## 状态机

```text
propose ──accept──▶ active ──forget──▶ deleted
   │                  │
   ├──reject──▶ rejected
   └──edit────▶ proposed

active + 已审核 compact 来源 ──▶ archived（仅审计）
```

- 推断出的习惯只能 `proposed`。
- 用户明确“记住”且 scope 清楚时可写 `active`。
- 用户明确陈述的环境事实可立即写工作区 `active`。
- 工作区提升到用户级时只能创建用户级 `proposed`。

## A. 使用召回的触发点

### 会话启动

`boot` 只加载 active。DSH/Kimi 按 `memoryBootCharBudget` 控制用户+工作区合计字符，`core` 优先；被预算省略的条目仍在磁盘上 active，只报告省略，不删除。

### 新任务、主题切换和关键决策

- 新任务涉及用户偏好、工具选择、项目命令或环境时召回相关条目。
- 主题明显切换、摘要后细节缺失、进入架构/环境等关键决策时再次召回。
- 简单明确任务若 boot 已包含所需规则，不重复检索；禁止每轮全量注入。

新增命令：

```bash
python "<skill>/scripts/companion.py" memory recall --host <host> --workspace . \
  --query "这个项目如何做设置保存" --file dsh-plugin/client.js --scope all --limit 6 --json
```

`recall` 使用标准库对 scope、kind、tags、文本和证据做确定性匹配，不调用模型、不读取对话原文，只返回 active。每项带 scope/id/score/matched，便于追溯。

### 冲突

优先级：用户当前指令 > 用户明确给出的作用域约定 > 工作区 active > 用户 active。当前指令冲突时询问更新记忆还是仅本次忽略；两条 active 冲突时给出 supersede 建议，不静默删除。

## B. 候选沉淀的触发点

以下事件自动触发“是否需要沉淀”的判断，但除用户明确授权的例外外，只写 `proposed`。`memoryNudgeEnabled=true` 时，Kimi/DSH hook 对明确“记住/以后都/这个项目都”和可能的持久纠正注入协议提醒；提醒不保存原文，推断候选在任务收尾集中审核。

1. **明确记住**：用户说“记住/以后都/这个项目都……”时立即整理；scope 未说明时询问全局还是项目。
2. **持久决策被确认**：用户确认长期偏好、项目约定、架构决策或验收结论后，在任务收尾判断是否有复用价值。
3. **重复可靠证据**：同一稳定行为在不同任务或会话出现至少 2 次可靠证据；单次偶然选择不成为规则。
4. **环境声明**：纯开发、无硬件、离线等事实立即写工作区 active；后续变化时建议替代旧事实。
5. **交接/压缩前**：存在尚未沉淀的持久事实时先形成候选摘要；不写整段对话、临时工单或当前 bug 进度。
6. **重复/过期/冲突**：形成编辑、合并或替代建议，不自动删除。

候选在当前任务不打断收尾后集中呈现，每批包含文本、证据、置信度和建议 scope。用户逐条或批量 accept/edit/reject 后，才报告哪些已生效及存储位置。

禁止后台扫描对话、自动把重复发言转正、保存原始 prompt、把临时任务状态写成长期记忆。

## C. 合并与归档触发点

以下情况触发 `memory audit`：启动预算不足、active 摘要过长、发现重复/近似重复、证据过期或用户主动整理。audit 只报告，不修改。

`memory compact` 必须先向用户展示保留目标、待合并来源和替换文本，用户明确批准后才带 `--yes` 执行。目标条目更新，来源转为 `archived` 并保留审计链接；不得顺带批准其他 proposed。

不按时间自动归档、不按对话轮数自动删除、不在会话结束时自动清理。空间不足时请求审核，不静默丢弃。

## 条目结构

```json
{
  "id": "u-20261031-a1b2c3",
  "status": "active",
  "kind": "habit",
  "text": "沟通使用中文，代码、命令和报错保留原文。",
  "detail": "不要翻译 stack trace；必要时给中文解释。",
  "evidence": ["用户多次要求保留原文"],
  "confidence": 0.9,
  "source": "conversation",
  "tags": ["language"],
  "created_at": "2026-10-31T14:00:00+08:00",
  "updated_at": "2026-10-31T14:00:00+08:00",
  "approved_at": "2026-10-31T14:01:00+08:00"
}
```

kind：`workflow`、`habit`、`preference`、`convention`、`environment`、`decision`、`fact`、`reminder`。

## 适合与不适合保存

适合：稳定的沟通偏好、项目命令/风格、已验证架构决策、开发环境事实。不适合：秘密、原始对话、心理画像、一次性选择、重复条目、临时任务状态。

## 常用命令

```bash
memory show --scope all --status all
memory recall --scope all --query "设置保存" --file templates/settings.js
memory propose --scope user --kind habit --text "..." --evidence "..."
memory review --scope all
memory accept <id> --scope user
memory edit <id> --scope workspace --text "..."
memory reject <id> --scope workspace
memory promote <workspace-id>
memory audit --scope all
memory compact --scope user --target <id> --sources <ids...> --text "..." --yes
memory forget <id>
memory status
```

隐私：记忆只保存在本机，证据引用短摘录并脱敏；用户要求查看、导出或删除时提供对应命令。
