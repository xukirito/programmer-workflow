# Leader 编排 · 三类 Agent、动态专家与证据闭环

仅用于 DSH/Kimi。所有命令显式携带 `--host dsh|kimi`，不得根据 cwd 推断宿主，也不得绕过宿主 Plan/read-only 权限。

## 角色与专业分离

顶层只有三类 Agent：

| 类别 | 数量与职责 | 模型路由 |
|---|---|---|
| `lead` | 唯一用户接口，不并行；汇总需求、分派、集成、交付 | 主会话当前模型；配置仅为偏好 |
| `routine` | 普通执行，可多个并行；边界清楚的工单 | `agentOrchestrationRoles.routine` |
| `complex` | 复杂执行，可多个并行；高风险、复杂契约、升级返工和最终评审 | `agentOrchestrationRoles.complex` |

`code/docs/prototype/reviewer` 是 `specialization`，不是 Agent 分类。执行 Agent 加载工单的 `skill` 后成为对应专家。最终评审也是 complex 执行实例加载 `programmer-reviewer`，不再有独立 reviewer Agent 或 escalation 路由。

## 是否编排

`agentOrchestrationMode`：

- `off`：不创建工单。复杂可分离任务只说明可开启及成本收益，由用户决定；不得替用户改配置。
- `adaptive`（默认）：简单任务直接处理；复杂可分离任务编排前用一句话说明。
- `always`：复杂任务始终编排，简单任务仍直接处理。

值得编排的信号：多个独立工作流、写集不相交可并行、高风险跨模块、需要隔离评审、失败需要隔离。小任务或紧耦合任务不多开。

## 标准流程

1. Leader 一轮澄清目标、范围、保留项、非目标和验收。
2. 创建有序 run spec；顺序只决定同文件写入顺序，不相交写集可并行。
3. Plan 模式先获用户批准。
4. 每次 run 核对专家 Skill 和三类模型路由；无效显式路由明确失败，不静默替换。
5. 分派 ready 工单：routine/complex 执行 Agent 加载指定专家 Skill。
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
      "checks": ["python tests/test_api.py"],
      "done_when": ["新用例通过且旧响应不变"]
    }
  ]
}
```

`skill` 可省略，默认来自 `agentOrchestrationSkills[specialization]`。兼容旧 `role=code|docs` 和 `difficulty=routine|complex`，新 run 统一写 `execution_class` 与 `specialization`。

初始化：

```bash
python "<skill>/scripts/companion.py" orchestration init --host <dsh|kimi> --workspace . --spec .programmer-workflow/run-spec.json
```

同文件依赖由 ticket 顺序派生；前置失败会阻断后续写入，不让冲突扩大。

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

## 模型路由与升级

- Kimi：`model` 填 `[secondary_model]` alias，`provider` 无意义。
- DSH：provider/model 成对，允许 reasoning effort。
- lead 使用宿主当前主模型；lead 路由异常只警告，不阻断 init。
- routine/complex 显式路由无效会报错；留空表示继承。
- `orchestration escalate` 返回 complex 路由，含义是“同一工单升级执行级别”，不是新增 Agent。
- 评审固定 complex；配置模型时，review 记录必须带匹配的 `model_route`。

```bash
companion.py orchestration route --host <host> --workspace . --role code --difficulty routine
companion.py orchestration route --host <host> --workspace . --role code --difficulty complex
companion.py orchestration route --host <host> --workspace . --role reviewer
```

## 旧配置迁移

读取旧五角色配置时：

- `lead → lead`；
- `routine` 优先旧 `code`，为空再 `docs`；
- `complex` 优先旧 `escalation`，再 `reviewer/code/docs`；
- 旧 `code/docs.skill` 迁移到 `agentOrchestrationSkills`。

保存后只写新结构，旧 run 文件不在线改写，新 run 使用新合同。

## 锁维护与恢复

- `locks` 只读；`locks --clear` 仅清理指定 run 的 owner 记录，不能清理 active ticket。
- `recover --confirm-stopped` 用于已停止 Worker 的 active ticket，标记 unresolved 并释放锁。
- `abandon --confirm-stopped` 停止工作；已交付/待评审 run 不允许 abandon。
- failed/unresolved 依赖向下游传播 blocked；通过原锁/证据流程 reopen，达到 `agentOrchestrationMaxReworkRounds` 后交给用户。

完整命令：`status/acquire/observe/result/review/recover/reopen/abandon/locks/escalate`，参数与原有 CLI 保持一致。
