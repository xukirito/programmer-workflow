# Programmer Workflow 0.2.0 更新说明

- 版本：**0.2.0**
- 状态：源码已推送到 GitHub；**未创建 Git tag，未发布 npm 包，也未创建 GitHub Release**
- 适用宿主：DeepSeek Harness（DSH）、Kimi Code、CodeBuddy、Claude Code、Cursor、Codex、通用项目
- 中文说明对应源码目录中的 `VERSION`、`package.json`、`dsh-plugin/package.json`、`kimi.plugin.json`、`.claude-plugin/*` 与 CLI/Host 常量

## 一、本次更新概览

0.2.0 完成了第二轮评审报告中的本地修复，并把 Agent 编排的默认行为和复杂需求提示补齐。核心变化：

1. **Agent 编排状态机修复**：锁清理、结果证据完整性、放弃/重开边界、同文件锁归属和返工上限全部收紧。
2. **Agent 编排默认行为明确**：默认 `adaptive`；简单任务单 Agent，复杂可分离任务才编排；`off` 时遇到复杂需求只提示可开启并说明优缺点，不会静默开启。
3. **跨宿主记忆隔离**：Kimi/CodeBuddy 不发现、不导入 DSH 记忆，手工来源路径也不能绕过；旧数据保留原处。
4. **DSH/Kimi 运行与适配修复**：Node 测试在沙箱中明确跳过真实 spawn、设置面整数范围统一、设置页保存后 boot 立即生效。
5. **版本统一**：所有 manifest、CLI/Host 常量升级到 **0.2.0**，避免把已安装的 0.2.0 副本降回 0.1.1。

## 二、Agent 编排

### 默认值

`agentOrchestrationMode` 默认为 **`adaptive`**，设置页的“启用 Agent 编排”开关默认开启。

- `off`：全部任务保持单 Agent。
- `adaptive`：简单/低耦合任务单 Agent；只有复杂且可分离的任务按需编排。
- `always`：复杂任务始终编排，不再逐次判断是否值得；简单任务仍直接处理。
- 三种模式都仍受宿主 Plan / read-only / 沙箱权限限制。

### 复杂需求提示

- `off` + 复杂需求（多个独立 code/docs 工作流、可并行的分离写集、高风险跨模块改动、需要隔离评审的模糊契约、失败必须隔离等）：Lead 必须说明编排当前关闭、可以开启，列出优缺点并等待用户决定；**不允许静默开启，也不允许手改 `config.json`**。
- `adaptive` 即将编排：先用一句话说明“本次复杂任务将使用编排，可关闭”再开始。
- `always`：复杂任务不重复询问。
- 简单/低耦合任务不提示，避免打扰。

### 优缺点（已写入协议）

- 优点：隔离专家上下文；分离文件可并行；同文件锁 + base/final 哈希证据；一次证据门禁评审；失败只阻塞下游；返工次数有界且状态可恢复。
- 缺点：更多模型调用、时延和 token 成本；需要配置路由/专家 Skill，协调成本更高；增加评审与可能的返工；对小型或强耦合改动不划算。

### 状态机与证据

- `locks --clear` 必须带 `--run`，只清理该 run 自己的 owner 锁和 `locks.active` 记录，不改变 run/票状态；仍有 active 票时拒绝，要求先 `recover --confirm-stopped` 或 `abandon`。
- Worker 的 `actual_files` 必须与工单 `write_files` 完全一致；缺失、越界、空报均拒绝，保证每条写路径都有 base/final 哈希证据。
- `abandon` 在目标为空时 no-op；拒绝 `delivered` / `ready_for_review` run；同文件 pending 票被放弃时不会清掉其他 active 票的锁。
- `reopen` 由独立 `rework_count` 限流；达到 `agentOrchestrationMaxReworkRounds` 后拒绝重开，`review_round` 仅作审计计数。
- Lead 路由改为偏好快照：不再阻断全部 `orchestration init`，非法 Lead 只产生 boot/status 警告；Worker/Reviewer/escalation 仍严格校验。

## 三、跨宿主记忆隔离

- 非 DSH 宿主不发现、不导入 `<DSH_HOME>/programmer-workflow`；手工 `legacy-import --source` 指向 DSH 路径也会被拒绝。
- 守卫使用 `hostHome('dsh')` / `DSH_HOME` 与 `PROGRAMMER_WORKFLOW_LEGACY_HOME` 的实际解析，不写死 `os.homedir()`。
- 仅保留宿主隔离前的旧共享根 `~/.workflow-companion` 一次性显式导入；没有新增 `--allow-cross-host` 放行开关。
- DSH 旧记忆原样保留，不会丢失；确需迁移时在 DSH 内导出并人工审核后，在目标宿主建立独立记忆。
- README/README.en、CHANGELOG、迁移教程与设置页说明均已同步。

## 四、DSH / Kimi 运行修复

- **R2-01**：prompt coach 的 runner 可注入；测试用能力探测（`spawnSync`）区分真实子进程覆盖，沙箱内输出明确 `SKIP: ... EPERM`；`tests/run_tests.py` 支持 `WC_SKIP_NODE=1` / `WC_NODE=none`，Node 低于 `engines` 只警告一次。
- **R2-04**：跨宿主 DSH 记忆导入在 JS 与 Python 两侧都拒绝，并有 JS/Python 回归测试；“页面不出现 DSH 旧记忆导入入口”。
- **R2-06**：Kimi 下 provider 字段禁用并标注“仅 DSH 使用”；Kimi Lead 使用 `secondary_model` alias；Lead 提示文案明确“宿主当前主模型，不自动派发或切换”。
- **R2-09**：设置页测试增加有界 readiness 检查，避免启动竞态；大请求体拒绝仍返回可读 400。
- **R2-11**：DSH Host 与 Python 设置面使用相同的整数 min/max，越界返回字段名和范围，不再静默 clamp。

## 五、验证结果

| 场景 | 结果 |
|---|---|
| `python tests/run_tests.py`（DSH workspace-write 沙箱，自动探测 Node） | **157 tests, OK, skipped=1** |
| 普通终端（非沙箱）`python tests/run_tests.py` | **157 tests, OK, 0 skipped** |
| `WC_NODE=node` / `WC_SKIP_NODE=1` | 分别 157 OK（1 skip）/ 157 OK（5 skip） |
| 模拟 `spawn EPERM` | 2 条明确 `SKIP:`，其余断言继续执行 |
| `docs --check --spec docs/spec.json` | 27 模块 / 42 功能，通过 |
| 生成页面 | 已用 Edge headless 截图并人工读取，v0.2.0 文案与布局正常 |

安全性/完整性检查：提交前已扫描改动文件，未发现 token、私钥、密码或真实账号凭据；个人机器路径已替换为占位符；`.tmp-tests/`、`.programmer-workflow/`、`__pycache__` 等临时产物未纳入提交。

## 六、已知限制

- **真实 Kimi 会话未验证**：三个 agent 角色是否被 Kimi 加载器发现、真实调用、`UserPromptSubmit` 在中文输入下的行为仍需人工执行；manifest 静态检查通过不等于加载器验证通过。
- **真实 DSH 用户回合未验证**：prompt coach 的主会话注入、真实子代理不注入、以及复杂需求提示的实际模型行为，尚未在真实用户回合中观察。
- **真实迁移/回滚未执行**：仍为临时目录与契约测试；真实用户数据迁移前请先备份。
- 本版本未创建 Git tag、未 npm publish、未创建 GitHub Release；发布策略由维护者决定。

## 七、升级与安装注意

1. 安装/升级前先备份现有宿主数据目录。
2. Kimi 若已经安装 0.2.0，不要用 0.1.1 覆盖；本版本所有版本字段已统一为 0.2.0。
3. DSH 使用根包安装或 `dsh plugin --profile web add github:xukirito/programmer-workflow`；Kimi 使用 `/plugins install`，测试前确认实际安装副本路径。
4. 设置保存后重新运行 `companion.py boot --host <dsh|kimi> --workspace . --json` 可确认新配置已生效。
