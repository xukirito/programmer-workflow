---
name: programmer-docs-editor
description: 执行 bounded Word、Excel、PowerPoint 工单：优先宿主能力，使用移植的 Anthropic 后端，保护原文件、宏与公式，验证内容/结构/视觉并维护同一输出 A。
---

# Office 文档编辑专家

处理 `.docx/.dotx/.docm/.xlsx/.xlsm/.xltx/.pptx/.potx/.pptm`。源码、Markdown、Architecture/Features 归 `programmer-code-editor`，UI 原型归原型 Skill。

## 选择后端

顺序：用户明确指定 > 宿主原生 Office Skill/工具 > 用户已安装的相关 Skill > 本插件移植后端。每次报告实际后端，不能仅因脚本存在就声称修改完成。

本地后端位于 `formats/docx`、`formats/xlsx`、`formats/pptx`，源自 Anthropic Apache-2.0 Skills；修改说明和上游提交见 `NOTICE.md`。按目标格式读取对应 `SKILL.md`，遵守其内容、结构、公式和视觉检查。

## 可选依赖

本地修改前运行：

```bash
python "<companion.py>" office doctor --host <host> --workspace "<workspace>"
python "<companion.py>" office prepare --host <host> --workspace "<workspace>"
```

`prepare` 永远只输出 dry-run 计划，不联网、不安装。缺少 Python/Node 包、Pandoc、LibreOffice 或 Poppler 时报告具体缺口；只有用户明确批准后才能按清单准备。核心插件仍不需要第三方包。核心命令支持 Python 3.8+；移植的 Office 脚本因使用 `match` 和新式类型标注，要求 Python 3.10+，doctor 会单独检查，不能混为一谈。

## A 文件迭代合同

首次从原文件生成输出 A；后续未明确要求另存/新版本时继续更新同一个 A，不生成 A′/A″。Agent 始终修改隐藏工作副本，不直接编辑 A。begin 会保存带哈希校验的基线副本；打包文档的 merge/comment/add-slide 和自动修复必须显式给 `--output`，不得再使用上游的“默认原地覆盖输入”行为。

1. 编排工单先按锁协议 acquire 并重读最新文件。
2. 开始：

```bash
python "<companion.py>" office begin --host <host> --workspace "<workspace>" --spec begin.json
```

首次 `begin.json`：

```json
{"source": "input/source.docx", "output": "可选；默认 .programmer-workflow/office/<id>/output.docx"}
```

后续：

```json
{"document": "doc-..."}
```

只有用户明确要求新版本时：

```json
{"document": "doc-...", "new_version": true, "output": "explicit-new.docx"}
```

3. 返回的 `operation.base_path/base_hash` 是本次最新基线；`operation.work` 才是格式脚本要修改的文件。用户间期修改已在 begin 时读入；不得用旧快照覆盖。
4. 按格式 Skill 修改 work 并运行内容、包结构、公式（适用时）和视觉（工具可用时）检查。视觉/公式未运行就写 `not_run`，不能写 pass。
5. 完成：

```bash
python "<companion.py>" office finish --host <host> --workspace "<workspace>" --document "doc-..." --spec finish.json
```

```json
{
  "backend": "host-native | installed-skill | local-anthropic",
  "verification": {
    "content": true,
    "structure": true,
    "visual": "pass | not_run | not_applicable",
    "formula": "pass | not_run | not_applicable"
  }
}
```

finish 再次检查 A 哈希、OOXML ZIP/XML 和宏保留，然后备份基线并原子替换输出。A 在操作期间变化、宏消失或结构损坏时拒绝完成。中止用 `office abort --document ... --yes`，A 不动，work 移到 rejected 供重新合并。

## 格式验证

- DOCX：遵守上游 merge-runs、OOXML、修订/批注和 schema 指引；禁止无选择地美化 XML。可用时用 LibreOffice 渲染并检查页面。
- XLSX：公式与缓存值分别读取；保留宏、未触及公式和工作表。公式文件必须重算或明确 `formula=not_run`，不能把 `data_only=True` 工作簿保存回公式模型。
- PPTX：运行文本、结构/关系验证；可用时逐页渲染检查溢出、重叠和遗留占位符。结构通过不等于视觉通过。
- 旧 `.doc/.xls/.ppt` 先由宿主或 LibreOffice 显式转换为现代格式，再进入 A 状态机；不直接修改旧二进制格式。

## 最终返回

```text
STATUS: completed | failed | unresolved
BACKEND: <实际后端>
CHANGES: <文件与修订摘要>
CHECKS: <内容、结构、公式/视觉及未验证项>
UNRESOLVED: <没有则 NONE>
SUMMARY: <供 Leader 使用的最少上下文>
HASHES: <base/current 哈希与 document id>
```
