# Leader 编排 · 执行路径、动态专家与证据闭环

仅用于 DSH/Kimi。命令显式携带 `--host dsh|kimi`，不得根据 cwd 推断宿主，也不得绕过宿主 Plan/read-only 权限。

## 先选执行路径

| 路径 | 使用条件 | 质量门 |
|---|---|---|
| `direct` | 一个任务由当前 Agent 完成；简单或紧耦合工作不强行拆分 | 正常局部检查 |
| `single_delegate` | 单条复杂分析、上下文隔离，或用户显式指定可用模型 | 一个 bounded 子 Agent 与局部检查，不创建多工单 run |
| `run` | 至少两个可分离工单，并行/隔离收益大于协调成本 | 集成检查后一个 complex 实例加载 reviewer 做一次语义评审 |

不设置“小修复/大修改”分类门，也不按行数或文件数决定是否遵守质量规则。最小修改、公开契约、回归验证和锁协议始终生效。设计参考由显式重构/架构需求或 `design_signals` 触发，不能因 token 预算省略。

分诊记录目标、路径、理由、风险、耦合/写集、难度、不确定性和用户覆盖项。需求不清先澄清；机械失败或证据不足可升级。模型负责提供任务事实，CLI 负责验证合同和记录，不调用额外分类模型。

设计信号使用封闭集合：`public-contract`、`cross-module`、`data-schema`、`shared-state`、`state-machine`、`concurrency`、`resource-lifecycle`、`new-extension-point`、`architecture-change`。任一信号出现时，triage 返回 `required_references=[programmer-code-editor/references/maintainability.md]`；Leader 必须把它放入对应工单的 `required_references`，执行 Agent 写入前读取。无信号的局部任务不加载完整参考，但工程质量底线仍生效。

```bash
python "<skill>/scripts/companion.py" orchestration triage --host <dsh|kimi> --workspace . \
  --spec .programmer-workflow/triage.json
```

```json
{
  "goal": "一个可观察结果",
  "execution_class": "routine|complex",
  "separable": false,
  "tickets": [],
  "risk_flags": ["public-contract"],
  "design_signals": ["public-contract"],
  "requested_model": "可选，宿主 secondary_model alias",
  "current_model": "可选，宿主实际报告值；未知时省略",
  "available_models": [],
  "requires_isolation": false,
  "reasons": ["为什么选择该路径"],
  "uncertainties": ["仍需核实的事项"]
}
```

## 模型路由

- Lead 始终使用宿主当前主会话模型；保存的 lead 路由不参与运行决策，不读取 `default_model` 猜测当前模型。
- `requested_model` 是用户请求，`effective_model` 是实际执行；交接同时记录 `route_source` 和 `fallback_reason`。
- Kimi 请求 alias 在宿主公布的 `[secondary_model]` pool 中时，只派一个该模型 complex 子 Agent。
- Kimi 未配置 pool 或路由留空时沿用当前会话模型。若委派只是为了换模型，直接由当前主 Agent 完成，提示 `route_source=current_session` 与 `fallback_reason=requested_route_unconfigured`，不得声称使用了请求模型。
- 需要上下文隔离而未配置模型时，可派一个继承当前模型的子 Agent。
- 已显式配置但宿主报告无效的 routine/complex 路由明确报错并列出可用 alias，不伪称成功。
- DSH provider/model 成对；未配置请求路由时同样回退当前会话。lead 配置不自动派发或切换主模型。

## 角色与专业

顶层只有 `lead/routine/complex` 三类 Agent。`code/docs/prototype/reviewer` 是 specialization，不是 Agent 分类：

- `code`：源码、Markdown、Architecture/Features 等工程文档。
- `docs`：Word、Excel、PowerPoint 等 Office 文档。
- `prototype`：UI/美术/模型原型。
- `reviewer`：机械证据通过后的只读语义评审，固定 complex。

最终评审是 complex 执行实例加载 `programmer-reviewer`，不再有独立 reviewer Agent 或 escalation 路由。

## 是否创建完整 run

`agentOrchestrationMode`：

- `off`：不创建完整 run。可分离复杂任务只说明可开启及成本收益，由用户决定；不得替用户改配置。用户明确要求的单次 direct/single_delegate 不被误判成多 Agent run。
- `adaptive`（默认）：简单任务直接处理；可分离复杂任务编排前用一句话说明。
- `always`：可分离复杂任务始终编排，简单任务仍直接处理。

值得 run 的信号：多个独立工作流、写集不相交可并行、高风险跨模块、需要隔离评审、失败需要隔离。小任务、单条分析或紧耦合任务不多开。

## 标准 run 流程

1. Leader 一轮澄清目标、范围、保留项、非目标和验收。
2. 创建有序 run spec；顺序只决定同文件写入顺序，不相交写集可并行。
3. Plan 模式先获用户批准。
4. 每次 run 核对专家 Skill 和 routine/complex 路由；无效显式路由明确失败，不静默替换。
5. 分派 ready 工单：执行 Agent 加载指定专家 Skill。
6. 记录结果和局部检查，Leader 统一运行集成检查。
7. 全部机械证据通过后，一个 complex 执行实例加载 `programmer-reviewer` 只读评审。
8. PASS 交付；NEEDS_CHANGES 只做有界原范围返工。普通执行失败可升级为同一工单的 complex，不新增角色。

## Run spec

```json
{
  "title": "短标题",
  "goal": "可观察结果",
  "must_keep": ["既有行为"],
  "must_not": ["范围外修改"],
  "tickets": [
    {
      "ticket_id": "code-api",
      "execution_class": "routine",
      "specialization": "code",
      "skill": "programmer-code-editor",
      "goal": "一个有界修改",
      "read_files": ["src/api.py", "tests/test_api.py"],
      "write_files": ["src/api.py"],
      "must_keep": ["响应 schema"],
      "required_references": ["programmer-code-editor/references/maintainability.md"],
      "checks": ["python tests/test_api.py"],
      "done_when": ["新用例通过且旧响应不变"]
    }
  ]
}
```

初始化：

```bash
python "<skill>/scripts/companion.py" orchestration init --host <dsh|kimi> --workspace . --spec .programmer-workflow/run-spec.json
```

同文件依赖由 ticket 顺序派生；前置失败会阻断后续写入。

## 并行与同文件互斥

- routine/complex 共用 `agentOrchestrationMaxWorkers`；只有 ready 且锁可用的工单并行。
- 每个 Worker 一次性原子获取全部写文件；规范路径排序避免死锁。
- 取锁后必须重读最新文件，不能用旧快照整块覆盖。
- `observe` 返回交接哈希；Leader 记录结果后释放锁并推进队列。
- 只有确认 Worker 已停止才能恢复锁；哈希漂移或越权文件停止流程。
- 锁不代替语义冲突评审和回归测试。

## 结果证据

Worker 返回后由 Leader 记录。`actual_files` 必须精确覆盖全部 `write_files`：

```json
{
  "status": "completed",
  "summary": "一个有界修改",
  "actual_files": ["src/api.py"],
  "checks": [{"command": "python tests/test_api.py", "status": "pass"}]
}
```

缺失、额外或空文件报告都会被拒绝；评审重新计算哈希并拒绝漂移。

## 升级、锁维护与恢复

- routine/complex 显式路由无效会报错；留空表示继承当前会话。
- `orchestration escalate` 返回 complex 路由，含义是同一工单升级执行级别。
- 评审固定 complex；配置模型时 review 记录必须带匹配的 `model_route`。
- `locks` 只读；`locks --clear` 仅清理指定 run 的 owner 记录，不能清理 active ticket。
- `recover --confirm-stopped` 用于已停止 Worker 的 active ticket，标记 unresolved 并释放锁。
- `abandon --confirm-stopped` 停止工作；已交付/待评审 run 不允许 abandon。
- failed/unresolved 依赖向下游传播 blocked；通过原锁/证据流程 reopen，达到 `agentOrchestrationMaxReworkRounds` 后交给用户。

完整命令：`triage/init/status/acquire/observe/result/review/recover/reopen/abandon/locks/escalate/route`。
