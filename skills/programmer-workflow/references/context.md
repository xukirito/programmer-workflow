# 项目上下文 · 短索引与证据化专题

仅用于 DSH/Kimi，所有命令显式传 `--host dsh|kimi`。项目上下文不是规则记忆，不能覆盖用户；它保存从代码证据形成的交接事实，推断出的用户习惯仍需记忆审批。

## 启动与召回

`boot` 只读取 `.programmer-workflow/context/INDEX.md` 和过期专题名称，受 `projectContextBootCharBudget` 限制。只有专题文件、关键词或集成与当前任务相关时才读取正文；过期专题必须先核对源码。

初始化：

```bash
python "<skill>/scripts/companion.py" context init --host <dsh|kimi> --workspace .
```

专题由 Agent 阅读关键证据后编写，证据文件必须存在。manifest 记录 size、mtime_ns 和 SHA-256；元数据不变时快速检查， `--full` 强制哈希，证据缺失始终视为过期。

```json
{
  "id": "serial-protocol",
  "kind": "integration",
  "title": "串口协议",
  "summary": "一行交接摘要",
  "body": "入口、版本、生命周期、错误、测试和未知项。",
  "evidence": ["src/device.py", "tests/test_device.py"],
  "keywords": ["serial", "device"],
  "confidence": "high"
}
```

kind 使用 `architecture`、`features`、`integration`、`handoff`。集成专题对应一个硬件、协议、SDK 或 API；区分“项目支持该能力”和“物理设备已连接”。不得包含凭据或私有端点。

```bash
companion.py context upsert --host <dsh|kimi> --workspace . --spec <topic.json>
companion.py context check --host <dsh|kimi> --workspace . [--full]
companion.py context affected --host <dsh|kimi> --workspace . <changed-files...>
```

## 验证后的增量维护

1. 对实际变更文件运行 `context affected`。
2. 没有专题证据匹配时，不改写无关摘要。
3. 架构、功能或集成变化时，只重读受影响证据，在测试通过后 upsert 对应专题。
4. 可记录一条已完成任务的短交接；临时工单仍留在 run state，不进入全局记忆。
5. 写入失败必须保留旧 manifest/专题可用；新会话通过哈希识别过期内容。

交互式 Architecture/Features 属于 `programmer-code-editor` 的工程文档职责，不在这里重复其生成规则；`programmer-docs-editor` 只处理 Office 文档。
