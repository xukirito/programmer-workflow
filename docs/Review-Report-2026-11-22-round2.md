# 第二轮检查报告：修复验证与剩余问题

- 报告日期：2026-11-22（第二轮）
- 对象：Kimi 对第一轮报告（`docs/Review-Report-2026-11-22.md`）的修复结果，以及新增的编排/配置实现
- 检查方式：全量测试（自动探测 Node）+ 第一轮复现脚本逐条回归 + 状态机/CLI 边界手工冒烟 + 代码审阅
- 结论：**第一轮 5 个 P0 与主要 P1 已修复并验证**；当前 141 个测试只有 1 个失败（DSH 沙箱内的 Node spawn 限制，属测试可移植性问题）。剩余 4 个 P1、8 个 P2，集中在“锁清理入口、评审证据完整性、跨宿主导入策略、测试门禁”。
- 本轮只读，未修改仓库文件。

---

## 1. 测试结果

命令：`python tests/run_tests.py`（`tests/run_tests.py` 现在会自动探测 PATH 上的 `node`）

结果：**141 tests, 1 failed, 1 skipped（约 42s）**

| 项 | 结果 | 说明 |
|---|---|---|
| `test_per_host_config_and_strict_rejection` | **FAIL** | Node 版 `host_plugin_test.mjs` 在 DSH 沙箱里执行 `prompt coach` 的真实 Python spawn 时得到 `spawn EPERM`，随后断言 `decision.messages.length === 2` 失败（实际 1）。正常终端不会出现（详见 R2-01） |
| `test_shell_launcher_syntax` | skipped | 已按第一轮建议改为“sh 不能启动就 skip”，✓ |
| `test_post_body_rules` | 通过 | 第一轮偶发失败本轮未复现；根因（就绪竞态）仍在，见 R2-09 |
| Node 测试（4 个） | 全部执行 | 因为自动探测到了 Node 18.15.0（低于 package.json `engines` 的 ^22.19） |
| 其余 135 个 Python 测试 | 通过 | 含新增回归：UTF-8 子进程、子代理跳过、--host 文档检查、失败阻塞/abandon、哈希漂移/reopen、上下文证据元数据 |

---

## 2. 第一轮问题修复验证

| 编号 | 项目 | 结果 | 证据 |
|---|---|---|---|
| PW-01 | 中文编码 | **已修复** | 同上复现脚本：中文完整 prompt `signals` = goal/context/scope/constraints/acceptance/output 6/6、`triggered=false`；Kimi hook 输出可 `decode('utf-8')`；`configure_stdio` 已接入 CLI 与 hook；进程 env 也加了 `PYTHONUTF8` |
| PW-02 | subagent 误注入 | **已修复** | `dsh-plugin/index.js` 按 `session.header.origin === 'subagent'` / `delegationDepth` 跳过；`tests/host_plugin_test.mjs:409-411` 有断言（但受 R2-01 影响在沙箱里跑不了） |
| PW-03 | 命令缺 `--host` | **已修复** | 4 个文档/专家 Skill 的命令均已带 `--host <dsh\|kimi>`；新增静态测试 `test_orchestration_documentation_commands_include_host` 通过 |
| PW-04 | 失败 run 卡死 | **已修复** | 实测：failed → run=blocked、下游 ticket=blocked、`next_action` 提示；ticket 级 abandon 释放锁；新 run 可正常 acquire 同一文件 |
| PW-05 | 返工闭环/评审哈希 | **已修复** | 实测：结果记录后改文件 → `review` 报 `files changed after result recording; reopen the affected ticket` 并置 `needs_changes`；`reopen → acquire → result → review` 通过；delivered 后直接再 review 被状态门禁拒绝 |
| PW-06 | 遗留锁 | **部分修复** | `orchestration locks` 可列出 path/run/ticket/acquired_at；acquire 报错已带 run_id。但 `--clear` 入口有 bug，见 R2-02 |
| PW-07 | 设置项无消费者 | **已修复** | `boot` 输出 `orchestration: mode/maxWorkers/maxReworkRounds`、`project context auto-update`、配置的路由；`review` 校验 reviewer route；`escalate` 命令替代死代码；`route --difficulty` 支持 complex → escalation |
| PW-08 | 每回合 spawn | **已修复** | JS 端先比较 `promptCoachCharThreshold` 再 spawn；失败只告警一次 |
| PW-09 | boot 哈希开销 | **已修复** | 证据记录 `size`/`mtime_ns`/`sha256`；实测 `context check`（默认）`metadata_hits=15, hashed_files=4`，`--full` 时 `hashed_files=19` |
| PW-10 | 证据存在性 | **已修复** | `context upsert` 对不存在证据报错；`check` 报 `missing_evidence` |
| PW-11 | 安装/角色接线 | **部分修复** | `install.ps1/.sh` 的 `project` target 也装两个专家 Skill；`kimi.plugin.json` 新增 `"agents": "./agents/"`。该字段是否被 Kimi 实际识别未经验证，见 R2-07 |
| PW-12 | 测试门禁 | **部分修复** | Node 自动探测、bash 环境 skip 已做；但自动探测引入了沙箱内必修的失败，且没有关闭开关，见 R2-01；版本仍未升，见 R2-10 |

**新增配置面检查结论**：11 个新配置键在 Python CLI、DSH Host、本地设置页、spec/文档之间保持一致；默认值、范围、持久化与 boot 暴露均正常。剩余问题：lead 路由校验时机（R2-06）、DSH 侧整数只校验“是整数”不校验范围（R2-11）。

---

## 3. 剩余问题

### R2-01（P1）Node 测试在 DSH 沙箱内必然失败，且没有关闭开关

**现象**：`tests/run_tests.py:19-22` 自动把 PATH 上的 `node` 写入 `WC_NODE`；`tests/host_plugin_test.mjs` 的 prompt coach 用例（`:399-404`）真实 spawn `python companion.py prompt-coach`，编码探针（`:423`）也调用 `mod.runCompanion`。DSH 沙箱禁止 Node 以管道 stdio spawn 子进程（`spawn EPERM`），于是：
- coach 失败后 fail-open，`decision.messages.length` 为 1 → 断言 2 失败；
- 即使跳过 coach 断言，后面的 UTF-8 探针也会 EPERM。

本机 PATH 的 node 还是 18.15.0，而 `package.json` `engines` 要求 `^22.19 || >=24`，测试环境与实际宿主不一致。

**为什么重要**：`prepublishOnly` 与日常 `npm test` 都跑这套；在 DSH 会话内（本项目的主要开发/验证环境）套件永远是红的，Kimi/维护者会被迫绕过门禁。

**修复建议（任选其一，推荐 1+2）**

1. 给测试加 spawn 能力探测：Node 启动时尝试 `spawnSync(process.execPath, ['-e',''], {stdio:['ignore','pipe','pipe']})`，`EPERM` 时把这些断言标记为 `SKIP: subprocess spawn unavailable in sandbox` 并以 0 退出；其余用例照常跑。
2. 把 coach 的决策逻辑做成可注入：`promptCoachPreStep(ctx, payload, next, run = runCompanion)`，测试传入 stub runner（不 spawn），真实 spawn 只在能力探测通过时覆盖；`tests/host_plugin_test.mjs` 的 UTF-8 探针同样按能力跳过。
3. `tests/run_tests.py` 增加显式关闭开关（例如 `WC_SKIP_NODE=1` 或 `WC_NODE=none`），并检测 Node 主版本低于 engines 时打印一次 warning。

**验收**：同一命令在 DSH 沙箱与本机普通终端下都 0 failed；输出中能看到明确的 skip 原因；普通终端仍覆盖真实 spawn。

---

### R2-02（P1）`orchestration locks --clear`：缺 `--run` 直接崩溃；带 `--run` 等于放弃整次 run

**现象 1（崩溃）**

```powershell
python skills/programmer-workflow/scripts/companion.py orchestration locks --host dsh --workspace . --clear --confirm-stopped
# Traceback ...
#   File ".../companion.py", line 888, in cmd_orchestration
# TypeError: expected string or bytes-like object
```

原因：`--clear` 分支把可选的 `args.run` 直接传给 `abandon()`（`companion.py:888-892`），`None` 进入 `RUN_ID.match(run_id)`。

**现象 2（语义）**：带 `--run` 时实际调用 `abandon` 的 run 级放弃逻辑（`orchestration.py:693,730`），会把整次 run 置 `abandoned` 并标记票据——但命令名叫 `locks`，文档（`references/orchestration.md:72`）也没写 `--clear`。用户以为只清锁，实际放弃 run。

**修复建议**

- `--clear` 在 argparse 层要求 `--run`（或要求 `--run` + 显式 `--abandon-run`）。
- 真正的“清锁”应只删除该 run 的 owner 文件与 `locks.active` 条目；若该 run 仍有 `active` 票，要求先 `abandon` 或 `recover`。
- 在 `references/orchestration.md` 的命令表里补 `locks [--run]` 与 `abandon` 的差别，并说明 `--confirm-stopped`。
- 加测试：无 `--run` 的 `--clear` 得到参数错误（exit 2，不是 traceback）；带 `--run` 时只清锁、不改 run 状态。

**验收**：两种调用都不再出现 traceback；`locks --clear` 不改变 run/票状态。

---

### R2-03（P1）评审证据可被 `actual_files` 子集绕过

**现象（实测）**：ticket 的 `write_files = ["a.txt","b.txt"]`，worker 的 result 只报 `actual_files: ["a.txt"]` → `record_result` 接受；之后从外部修改 `b.txt`，`review` 仍返回 `pass`、run `delivered`。

**证据**：`orchestration.py:529-540` 只对 `actual_files` 计算 hash 和 `base_hashes`；`record_review` 的哈希链（`:587-603`）也只遍历 `result.actual_files`。`write_files` 中未报告的路径既没有 hash 也没有评审。

**修复建议**

- 在 `record_result` 中要求 `set(actual_files) == set(ticket["write_files"])`（报错提示补全），或者无论 `actual_files` 报什么，都对全部 `write_files` 计算并记录 hash。
- **不要**只是把 `actual_files` 判空回退到 `write_files`（现有逻辑已如此，但显式子集仍被接受）。
- 加测试：子集被拒；或全量 hash 后省略文件漂移能被 review 捕获。

**验收**：worker 无法用少报文件让评审漏检；完整流程测试通过。

---

### R2-04（P1）跨宿主 DSH 记忆导入被禁用，但未文档化、插件侧未测试且不认 `DSH_HOME`

**改动事实**

- `skills/programmer-workflow/scripts/lib/migration.py`：`legacy_candidates` 移除非 DSH 宿主的 `.dsh/programmer-workflow`（`:268-271`）；`legacy_import` 对非 DSH 宿主拒绝来源位于 `~/.dsh` 的导入（`:963-974`，`cross-host DSH memory import is disabled`）。
- `dsh-plugin/index.js`：同样的候选移除（`pluginDataForHost`，`:486`）与导入拦截（`:989`，`已禁止跨宿主导入 DSH 记忆`）。

**问题**

1. 这是一次**行为变更**，但 `README.md`/`README.en.md`/`CHANGELOG.md` 的 Unreleased 都没有写；用户从 Kimi/CodeBuddy 侧看不到原因，会认为是“旧数据丢了”。
2. JS 侧守卫用 `os.homedir()`，没有走 `DSH_HOME`（自定义 DSH 数据根时拦截不到）；Python 侧用 `PROGRAMMER_WORKFLOW_LEGACY_HOME`/home——两边口径不同。
3. `tests/host_plugin_test.mjs` 没有任何 legacy-import 用例；只有 Python 侧新增了一个。（grep 确认）
4. 保留旧数据但禁止导入，也没有给用户显式导出/覆盖入口。

**修复建议**

- 在 README/README.en/CHANGELOG 与设置页迁移说明里写明：非 DSH 宿主不再发现/导入 DSH 记忆，以及原因。
- JS 守卫改用与 `dataPaths`/`hostHome` 一致的 DSH 根解析（尊重 `DSH_HOME`）。
- 增加 JS 侧测试：非 DSH host 调用 legacy-import 指向 DSH 路径 → 400 且不写文件；DSH host 自身仍可导入。
- 如仍需要迁移旧数据，提供带明确确认的覆盖入口（例如 `--allow-cross-host`），或在文档给出“在 DSH 内导出再在目标宿主导入”的替代流程。

**验收**：行为变更可见于文档/UI；JS 侧没有绕过路径；有对应测试。

---

### R2-05（P2）`abandon --run` 会把 delivered/ready_for_review 的 run 改成 abandoned

**现象（实测）**：一个已 `delivered` 的 run 执行 `orchestration abandon --run <id> --confirm-stopped` 后：`tickets: []`（没有票被改变），但 run 状态变成 `abandoned`，`next_action` 变成 “create a new run”。

**证据**：`abandon` 的 run 级目标集合只包含非终态票（`orchestration.py:693`），没有非终态票时集合为空，但后面仍无条件 `run["status"] = "abandoned"`（`:730`）。

**修复建议**：当 `target_ids` 为空时返回 no-op（或报错“没有可放弃的票据”）；`delivered`/`ready_for_review` 的 run 需要显式 `--force` 才能放弃，并保留审计字段。

**验收**：对已交付 run 的误操作不会抹掉交付状态；空集合时状态不变。

---

### R2-06（P2）`lead` 路由填错会让所有 run 初始化失败；Kimi 的 provider 字段无意义

**现象（实测）**：DSH 宿主只填 `agentOrchestrationRoles.lead.model`（如 `lead-model`）、不填 provider 时，`orchestration init` 直接失败：`role lead: DSH provider/model must be paired`。

**分析**：`create_run` 在 `:232` 无条件快照 `lead_route = role_route(workspace, "lead")`，而 lead 路由并不参与实际派发（文档 `references/orchestration.md:82` 明确说 Lead 用主会话模型）。结果是一个“仅作为偏好”的字段能阻断全部编排初始化。另：Kimi 下 provider 字段被 UI 显示为 “Provider（DSH）”，但 Kimi 只用 alias，provider 无实际作用。

**修复建议**

- 在设置页保存时校验 lead 路由（两个设置面都要），而不是在每次 `orchestration init` 时；或 lead 路由非法时仅在 boot/status 中警告，不阻断 init。
- Kimi 下隐藏/禁用 provider 字段，或明确标注“仅 DSH 使用”。
- 文档补一句“lead 路由只是宿主选择偏好，不参与自动派发”。

**验收**：lead 字段填错不会导致 `init` 失败而阻断所有 run；Kimi 设置页不误导。

---

### R2-07（P2）Kimi 的 `agents` 字段仍需实机验证

`kimi.plugin.json:12` 现在声明 `"agents": "./agents/"`（本轮新增），`tests/test_manifests.py` 的 `test_kimi_manifest` 只验证“字段存在且目录存在”，无法证明 Kimi 的插件加载器识别该字段。若 Kimi 忽略未知字段，`agents/code-worker.md` 等仍是“看起来有角色、实际不生效”；若 Kimi 严格校验未知字段，则可能导致插件加载失败。

**建议**：在真实 Kimi 会话里确认三个 agent 角色可被调用，并把结论写进 `CHANGELOG.md` Known limitations（该项已在 Unreleased 的 known limitations 里笼统提过“not run in real Kimi session”，建议改成针对 agents 的明确结论）；同时给 `kimi.plugin.json` 增加未知字段容错或版本声明（若 Kimi 支持 `schemaVersion`）。

---

### R2-08（P2）`reopen` 可反复绕过返工上限

`record_review` 只在 verdict=needs_changes 时检查 `review_round >= max_rework` 并置 blocked（`:604-607`）；而 `reopen` 允许 `blocked` run 直接重开（`:625-626`），且没有次数限制。于是“blocked → reopen → needs_changes → blocked”可以无限循环，`agentOrchestrationMaxReworkRounds` 实际上还能被人工绕过。

**建议**：把 reopen 计入 `rework_count`（或 `review_round` 只增不减），超限后要求显式 `--force`（并记录）；或在文档中明确“人工 reopen 不受上限约束”。

---

### R2-09（P2）`test_post_body_rules` 的就绪竞态仍在

本轮全量测试通过，但第一轮全量跑时曾出现 `ConnectionAbortedError`，单独运行通过，说明服务启动与客户端请求之间仍有竞态。建议在 `tests/test_settings.py` 的 `setUp` 里等服务就绪（轮询 `/state` 或重试一次请求），或把断言移动到“连接已建立”之后。

---

### R2-10（P2）版本与 CHANGELOG 自相矛盾

- `package.json:3`、`VERSION`、`kimi.plugin.json:3`、`.claude-plugin/plugin.json:3` 仍是 `0.1.1`；Unreleased 已包含两轮修复与大量新能力，发布时用户无法区分。
- `CHANGELOG.md` 的 Unreleased/Added 仍写着 “The Kimi manifest is unchanged (no `settings`, `configFile`, `apps` or `inject` fields)”，但本轮已给 manifest 增加 `agents` 并改了 hook 命令。需要改掉这句或注明“本次新增 `agents`”。

**建议**：发布前统一升版本（至少 `0.1.2`，若视为功能版本则 `0.2.0`），同步 4 个 manifest，更新 CHANGELOG 的 manifest 描述并重新生成文档。

---

### R2-11（P2）两个设置面对整数的严格度不一致

- Python 本地设置页：`config.py` 的 `INT_LIMITS` 会拒绝越界值并返回字段级错误（测试已覆盖）。
- DSH Host：`validateConfigInput` 只校验“是整数”（`dsh-plugin/index.js:259-263`），`normalizeConfig` 再静默 `clampInt`。直接调 API 传 `agentOrchestrationMaxWorkers: 99` 会被静默夹到 8，而不是返回错误。

对外部 API 使用者是个静默截断；两个设置面的行为不一致。建议 DSH 侧同样做范围校验并返回字段错误，或在文档里明确“clamp”。

---

### R2-12（P2）`abandon` 会清掉其他 ticket 的锁记录（状态显示错）

**现象（实测）**：ticket `one` 持有 `a.txt` 的锁；此时 abandon 同一文件的 pending ticket `two` 后，`status.active_locks` 变为空，但 `orchestration locks` 仍显示 `one` 持有 `a.txt`。原因：`abandon` 对目标票的每个 `write_files` 无条件 `locks["active"].pop(path)`（`orchestration.py:715-723`），没有确认 owner 是否属于该票。

**影响**：`status`/`next_action` 误报“没有活动锁”，可能让 Lead 误判可以并行派发或错误地 recover。结果记录本身不受影响（owner 文件仍在）。

**建议**：只有 `owner.run_id == run_id && owner.ticket_id == ticket["ticket_id"]` 时才 pop active/删 owner 文件；或者复用 `release()` 的逐文件归属检查。

---

## 4. 第二轮不要改坏的点（新增）

在第一轮 `docs/Review-Report-2026-11-22.md` 第 5 节之外，本轮确认以下行为是正确的：

1. `record_review` 的“ready_for_review 才可评审 + 评审前哈希链校验 + 漂移置 needs_changes”组合，是本轮最有价值的门禁，不要为方便回退。
2. `reopen` 的“受影响票据传递闭包（依赖 + 同文件重叠）”逻辑正确：实测重开失败票会同时解锁下游。
3. `role_route` 的 difficulty=complex → escalation 替换逻辑正确：实测 complex 工单拿到 escalation 的 model/effort，`role` 与 `skill` 仍是执行专家。
4. boot 的 `orchestration` 与 `project_context.autoUpdate` 暴露方式（含 model 路由摘要、不含凭据）没有问题。
5. `context` 的 `size+mtime` 快路径默认开启、`--full` 强制全量，实测 `hashed_files` 从 4 → 19，行为符合预期。
6. Kimi hook 的 `python -X utf8` 与 `configure_stdio` 双保险；DSH 的 env 双保险也不要删。

---

## 5. 验收清单

1. `python tests/run_tests.py` 在 DSH 沙箱与本机普通终端下均 0 failed / 0 error；沙箱内 spawn 相关用例显式 skip 并说明原因。
2. R2-01、R2-02、R2-03、R2-04 有对应回归测试；R2-05/06/11/12 有单元测试或状态断言。
3. 文档：`references/orchestration.md` 补 `locks` 与 `abandon` 区别；README/CHANGELOG 补跨宿主导入策略与 manifest `agents` 变更；版本号统一升级。
4. 真实 Kimi 会话验证：三个 agent 角色可调用、UserPromptSubmit hook 中文正常；真实 DSH 会话验证：prompt coach 注入、subagent 不注入、设置页新字段保存后 boot 立即生效。
5. 完成后给出：改动文件、测试输出摘要、未修项与原因。

---

## 6. 第二轮修复结果（2026-11-29 追加）

> 本节只追加，原始第 1–5 节保持原样。真实宿主没有实际执行的项目一律写“未验证”，不把静态检查或模拟当作真实宿主结论。

### 6.1 逐项结果

| 编号 | 状态 | 修复与验证 |
|---|---|---|
| R2-01 | 已修复 | `promptCoachPreStep(ctx, payload, next, run)` 支持注入 runner；`tests/host_plugin_test.mjs` 用 stub 覆盖决策（短输入、子代理、按原文继续、失败 fail-open），另用 `spawnSync` 能力探测区分真实子进程覆盖；沙箱内输出 `SKIP: ... (EPERM)`，其余断言照常跑。`tests/run_tests.py` 支持 `WC_SKIP_NODE=1` / `WC_NODE=none`，Node 低于 `engines` 只警告一次；`test_host_plugin.py` 用 UTF-8 解码 Node 输出，修复了中文/en-dash 输出在 GBK 下触发的 `IndexError`。 |
| R2-02 | 已修复 | 新增 `orchestration.clear_locks()`：必须 `--run`，只删除该 run 的 owner 文件和对应 `locks.active` 项，不改 run/票/队列/返工历史；该 run 仍有 `active` 票时拒绝并提示先 `recover --confirm-stopped` 或 `abandon`。CLI 不再调用 run 级 abandon；`references/orchestration.md` 增加 locks/recover/abandon 职责与 `--confirm-stopped` 条件。回归：`test_locks_clear_cli_requires_run_and_reports_no_traceback`、`test_clear_locks_refuses_active_worker_and_never_changes_status`。原崩溃（`None` 进入 `RUN_ID.match`）现在稳定 exit 2，stderr 有 `--run`，无 traceback。 |
| R2-03 | 已修复 | `record_result` 要求 `set(actual_files) == set(ticket.write_files)`；缺失、越界、显式空列表都拒绝，按工单顺序记录全部 base/final 哈希；`record_review` 再次校验历史 result 的覆盖集。回归：`test_actual_files_must_cover_every_write_file`（子集/空集拒绝，全量记录后改 `b.txt` 使 review 报 `HashMismatch`）。 |
| R2-04 | 已修复 | JS 守卫改用 `hostHome('dsh')`（尊重 `DSH_HOME`）+ `PROGRAMMER_WORKFLOW_LEGACY_HOME/.dsh`，并比较 realpath；Python 守卫同时检查 legacy home 与 `hosts.host_home('dsh')`。README/README.en/CHANGELOG/`docs/Migration.html`/`dsh-plugin/migration.html`/设置页说明写明：DSH 记忆不跨宿主发现或导入，手工 `--source` 不可绕过，旧文件保留；未新增 `--allow-cross-host`。回归：`host_plugin_test.mjs` 非 DSH host 指向 `DSH_HOME` 与 legacy `.dsh` 均 400、目标无 `memory.json`/`legacy-import.json`，DSH 自身合法导入 200；`test_cross_host_dsh_memory_is_not_discovered_or_imported`、`test_legacy_import_rejects_a_manual_dsh_source`。页面候选只含隔离前的 `~/.workflow-companion`，没有 DSH 旧记忆提示或导入按钮。 |
| R2-05 | 已修复 | run 级 abandon 在 `target_ids` 为空时 no-op（`changed=false`，状态不变）；`delivered`/`ready_for_review` 直接拒绝并提示新建 run。回归：`test_abandon_delivered_and_ready_for_review_keep_status`、`test_abandon_with_no_non_terminal_tickets_is_a_noop`。 |
| R2-06 | 已修复 | Lead 路由改为偏好快照：`lead_preference_route()` 不抛错，`lead_route_warnings` 写入 run 并在 `status`/`boot` 暴露；保存阶段两个设置面都校验 lead（provider-only 一律拒绝；DSH model 无 provider 拒绝；Kimi model alias 合法）。Worker/Reviewer/escalation 仍走严格 `role_route`。Kimi 设置页与 DSH Client 把 provider 字段禁用并标注“仅 DSH 使用”，Lead 文案明确“宿主当前主模型、不自动派发或切换”。回归：`test_lead_route_is_a_preference_not_an_init_blocker`、`test_lead_route_save_validation_is_host_aware`、`test_dsh_save_is_read_by_boot_cli`、host_plugin_test 的 Lead/整数保存用例。 |
| R2-07 | **未验证（需真实 Kimi 会话）** | 静态/清单层已覆盖：`kimi.plugin.json` 声明 `agents: ./agents/` 与 `UserPromptSubmit`；三个 agent frontmatter 无 `model`；hook 使用 `python -X utf8` 且 fail-open、不存原文。本次没有真实 Kimi 会话，不能声称 Kimi 加载器发现了这些 profiles，也不能声称 hook 在真实中文输入下已验证。人工清单见附录 A。 |
| R2-08 | 已修复 | 新增 run 级独立 `rework_count`，每次成功 reopen +1；达到 `agentOrchestrationMaxReworkRounds` 后 reopen 拒绝、`needs_changes` 时置 `blocked` 并抛错；`review_round` 仅审计、只增不减。回归：`test_reopen_limit_uses_independent_rework_count_and_archives_results`（上限内可重开、历史 result 归档、超限拒绝、`review_round` 不变）。 |
| R2-09 | 已修复 | `tests/test_settings.py` 的 `start_server()` 增加基于幂等 `GET /api/status` 的有界 readiness 检查；POST 不重试。大请求体仍返回可读 400（新增“请求体过大”断言与未写配置断言）。`test_post_body_rules` 连续 10 次单独运行 10/10 通过。 |
| R2-10 | 已修复（不发布） | 源码原先 0.1.1，但实际安装的 Kimi managed 副本已是 0.2.0；为避免降级，统一升级到 **0.2.0**：`VERSION`、根 `package.json`、`dsh-plugin/package.json`、`kimi.plugin.json`、`.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、Host `VERSION`、`config.py`、`companion.py`、README/README.en、Install/GitHub-Publish/Reinstall 文档与 `docs/spec.json`。CHANGELOG 已把 “Kimi manifest is unchanged” 改为明确新增 `agents` + `UserPromptSubmit`（仍无 `settings`/`configFile`/`apps`/`inject`）。未创建 tag、未 publish、未 push。 |
| R2-11 | 已修复 | DSH `validateConfigInput` 增加与 Python `INT_LIMITS` 相同的每字段 min/max，越界返回字段名与范围（如 `agentOrchestrationMaxWorkers 必须在 1–8 之间`），不再静默 clamp；边界值 1/8、0/3 可保存。回归：host_plugin_test 整数范围与边界用例、`test_integer_boundaries_are_savable`。 |
| R2-12 | 已修复 | abandon 只在 `owner.run_id` 与 `owner.ticket_id` 都属于被放弃票时才删 owner 文件/pop `locks.active[path]`；pending 同文件票被放弃时保留 active 票的锁、owner、queue 顺序，`status.active_locks`、`orchestration locks`、`next_action` 一致。回归：`test_abandon_pending_same_file_keeps_other_active_lock`。 |

### 6.2 测试命令与结果

| 命令 / 场景 | 结果 |
|---|---|
| `python tests/run_tests.py`（自动探测 Node，DSH workspace-write 沙箱） | **155 tests, OK, skipped=1**（`sh` 不可用）；Node 输出 `WARNING: Node 18.15 is below ... ^22.19.0 || >=24.0.0`；`host_plugin_test.mjs` 打印 2 条真实子进程 `SKIP: ... EPERM`，其余断言执行 |
| `WC_NODE=node python tests/run_tests.py`（同一沙箱） | **155 tests, OK, skipped=1** |
| `WC_SKIP_NODE=1 python tests/run_tests.py` | **155 tests, OK, skipped=5**；打印一次性显式跳过说明 |
| `WC_FORCE_NO_SPAWN=1 node tests/host_plugin_test.mjs`（模拟 EPERM） | exit 0；2 条 `SKIP: simulated spawn EPERM (WC_FORCE_NO_SPAWN=1)`；其余决策/配置/迁移断言继续执行 |
| 普通终端（非沙箱）`node tests/host_plugin_test.mjs` | `host plugin tests ok (0 real-subprocess check(s) skipped)`：真实 prompt-coach 注入 + UTF-8 流式探针执行 |
| 普通终端（非沙箱）`python tests/run_tests.py` | **155 tests, OK, 0 skipped**（同一命令在本机普通终端与 DSH 沙箱均 0 failed / 0 error） |
| R2-02/03/05/08/12 原场景回归（5 个用例单独运行） | 5 tests, OK；原 traceback、子集漏报、delivered 误改、无限 reopen、误清别票锁均已被断言覆盖 |
| `test_post_body_rules` 重复运行 10 次 | 10/10 OK |
| `python ... docs --check --spec docs/spec.json` | 通过：27 模块 / 42 功能 |
| Edge `--headless=new --no-sandbox` 截图（1440×900） | 已实际读取 `docs/Architecture.html`、`docs/Features.html` 截图：均显示 v0.2.0，新宿主隔离/Lead 文案可见，无布局错误 |

### 6.3 真实 DSH / Kimi 验证边界

已经执行：

- 普通终端真实 Node → Python `prompt-coach` 子进程与 UTF-8 流式输出通过；DSH 沙箱内同一路径被禁止，输出明确 `SKIP` 且不整段跳过宿主断言。
- DSH Host 合约：`tests/host_plugin_test.mjs` 全量通过（配置、迁移、prompt coach 决策/注入形状、子代理跳过、整数范围、Lead 校验、跨宿主导入拒绝）。
- 设置持久化：DSH 与 Kimi 的 `config.json` 保存后，独立 `companion.py boot --json` 能读到新值；`boot` 还暴露 `orchestration.warnings` 与 `leadUsesHostModel`。没有声称会追溯改变已启动会话的主模型。
- 显式模型路由：无效 Worker/Reviewer 路由仍报错，不静默回退；Lead 非法只警告，不阻断 init。

**未执行 / 不得声称**：

- 真实 Kimi 会话中的 `code-worker` / `docs-worker` / `reviewer` 发现与调用；`UserPromptSubmit` 在真实中文输入下的界面行为。见附录 A 的人工验证清单。
- 真实 DSH 主会话用户回合的话术注入，以及真实 spawn 子代理的长委派 prompt 不注入：本轮只验证了注入决策、消息形状、`origin=subagent` 跳过逻辑和真实 Python 子进程路径，没有制造真实用户回合或真实子代理运行来观察 UI/事件流。
- 真实用户数据上的迁移/回滚；仍是临时目录与契约测试。
- 真实 Kimi/Dsh 安装副本的升级或覆盖：只读取了版本与文件，没有反向覆盖源码，也没有执行安装。

### 6.4 版本与发布事项（需用户决定）

- 源码与 6 个 manifest/常量已统一为 **0.2.0**；安装侧 Kimi managed 副本本来就是 0.2.0，因此本次不是降级。
- 未创建 tag、未 `npm publish`、未 push、未创建 GitHub Release。是否以及何时发布 0.2.0 需要用户决定；本轮只保证源码内部一致。

### 附录 A：真实 Kimi 会话人工验证清单（R2-07）

以下内容需在真实 Kimi Code 会话中由用户执行并回传结果；插件侧不自动执行，也不把“通知里出现 profiles”当作调用成功。

1. 记录版本：读取 `<KIMI_HOME>\plugins\managed\programmer-workflow\VERSION` 与 `kimi.plugin.json` 的 `version`、`agents`、`hooks`（实际安装位置因机器而异）。若测试的是重新安装后的副本，先确认它是从当前工作区安装的。
2. 发现与调用：让 Lead 用 Agent/子代理工具实际调用 `code-worker`、`docs-worker`、`reviewer` 各一次（只读任务即可），要求返回各自契约（STATUS/CHANGES/...、VERDICT/...）。记录工具名、profile 名、是否报 unknown agent。
3. 模型：确认三个 agent Markdown 的 frontmatter **没有** `model:`；worker 模型来自 Kimi 的 `secondary_model` 池 alias，并在每次 `Agent(model=...)` 显式选择。
4. UserPromptSubmit：
   - 在设置页临时打开“长输入话术提示”（记录原值，测试后恢复），新会话提交一段 ≥1000 字的含糊中文 prompt（带唯一标记 `PWF_VERIFY_7f3a`），应看到最多 3 条中文建议和“按原文继续”；
   - 再提交同一 prompt + “按原文继续”，应无提示；
   - 在 `<KIMI_HOME>/programmer-workflow` 下搜索 `PWF_VERIFY_7f3a`，应不存在（Kimi 自己的宿主会话日志不属于插件存储，需单独说明）。
5. 回报格式：`VERSION / AGENTS(call) / FRONTMATTER / HOOK(zh) / BYPASS / RAW_PROMPT_STORED / notes`，每项 PASS/FAIL + 原始错误；未执行项写“未验证”。

---

## 7. 追加检查：Agent 编排默认值与复杂需求提示（2026-11-29）

### 7.1 默认值

- 代码与设置面默认 `agentOrchestrationMode=adaptive`；“启用 Agent 编排”开关默认开启（开关在 off ↔ adaptive 之间映射），`always` 不是默认值。
- 语义：`off` 全部保持单 Agent；`adaptive` 简单任务单 Agent，只有复杂且可分离的任务按需编排；`always` 让复杂任务始终编排，简单任务仍直接处理，三者都仍受宿主 Plan/read-only/沙箱限制。
- 当前工作区的 DSH `config.json` 是旧版文档（`version=0.1.0`，没有该字段），容错读取回退到 `adaptive`；实测 `boot --json` 的 `orchestration.mode=adaptive`，并不是 `off`。

### 7.2 新增的提示协议

- `off` + 复杂需求（多个独立 code/docs 工作流、可并行的分离写集、高风险跨模块改动、需要隔离评审的模糊契约、失败必须隔离的场景）：Lead 必须说明编排当前关闭、可以开启，并给出具体优缺点，等待用户决定；不得静默开启，也不得手改 `config.json`。用户拒绝则按单 Agent 完成。
- `adaptive` 即将编排：先用一句话说明将使用编排（并说明可关闭）再开始；`always` 不重复询问；Plan mode 仍走原有审批。
- 同步位置：`SKILL.md`、`references/orchestration.md`、`boot_text` 策略行、README/README.en、CHANGELOG、DSH Client 与 Python 设置页文案、`docs/spec.json`。
- 优点：隔离专家上下文、分离文件可并行、同文件锁 + base/final 哈希证据、一次证据门禁评审、失败只阻塞下游、返工有界且状态可恢复。
- 缺点：更多模型调用/时延/token 成本、协调与路由/Skill 配置成本、评审与可能返工、对小型或强耦合改动不划算。

### 7.3 验证

- 新增/更新测试：`test_orchestration_defaults_to_adaptive`、`test_boot_exposes_orchestration_and_context_policies`（off/adaptive 策略行）、`test_orchestration_default_and_off_mode_guidance`（文档、默认常量与两个设置面文案）。
- `python tests/run_tests.py`（DSH 沙箱）：**157 tests, OK, skipped=1**；普通终端：**157 tests, OK, 0 skipped**。
- `docs --check` 通过，重新 render 并读取截图（Architecture/Features 均 v0.2.0，含新文案）。
- 未验证：真实宿主中模型是否按该协议主动提示（属模型行为，依赖真实会话）；真实 Kimi 会话仍未执行，见附录 A。
