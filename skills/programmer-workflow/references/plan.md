# Plan 与 Full authority

Plan 是审核门，不是宿主权限系统。宿主决定能否编辑或执行，插件只决定普通工作是否需要先提交计划。

## 两种模式

| 值 | 行为 |
|---|---|
| `plan`（默认） | 生成 `plan.md` 或 `plan.html`，等待用户批准；批准后普通运行使用 `run --yes` |
| `full-authority` | 普通运行使用 `run --full-authority`；破坏性、凭据、发布、删除和越界操作仍需确认 |

`--yes` 与 `--full-authority` 互斥。旧 `requireRunConsent=false` 不提升为 full-authority。两种模式都不能绕过宿主 Plan/read-only/sandbox。

## 何时生成计划

- 用户要求先给方案；
- 修改跨多个文件、迁移、依赖或外部系统；
- 不能通过单次 revert 撤销；
- 范围、凭据、数据位置或测试策略不确定。

单文件拼写修正、只读查询或 Full authority 下已明确的小修复可直接进行。

## 工作流

1. 先读取证据和当前 git 状态。
2. 将计划写入宿主指定位置；插件默认计划规范可放 `.programmer-workflow/plan.json`。
3. 渲染：

   ```bash
   python "<skill>/scripts/companion.py" plan --host <host> --spec .programmer-workflow/plan.json --format md
   # 或 --format html；省略时使用设置中的 planFormat
   ```

4. 默认输出 `.programmer-workflow/plans/plan.md` / `plan.html`，也可用 `--out` 指定工作区内路径。旧根目录计划由 `workspace audit/tidy` 识别和显式迁移。
5. 等待用户明确批准；批准前不修改源码、不运行项目命令。
6. 批准后按计划执行并逐项核对；现实与计划不一致时停止并重新确认。
7. `plan` 使用 `run --yes`，`full-authority` 使用 `run --full-authority`；需要交互确认时可有意省略两者。

## 计划规范

```json
{
  "title": "短标题",
  "goal": "可观察结果",
  "context": "证据与约束",
  "mode": "Plan mode / 待审核",
  "assumptions": ["假设"],
  "steps": [
    {
      "title": "步骤",
      "change": "修改内容",
      "command": "可选命令",
      "why": "原因",
      "risk": "low|medium|high",
      "verify": "验证方式"
    }
  ],
  "verification": ["检查"],
  "rollback": "回退方式",
  "questions": ["真正的阻塞问题"]
}
```

`steps` 必填，最多 24 步。用户改变范围后重新生成，不沿用旧计划。

Markdown 适合 git 评审；HTML 适合可视化复核，但 HTML 不能自行批准执行。DSH/Kimi 的宿主 Plan 权限始终优先于本文件。
