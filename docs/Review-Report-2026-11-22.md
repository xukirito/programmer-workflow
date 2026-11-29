# 测试报告与问题清单：Programmer Workflow 未提交改动评审

- 报告日期：2026-11-22
- 评审对象：工作区 `git status` 中的全部未提交改动（28 个修改项 + 17 个新增项，含 `dsh-plugin/`、`skills/programmer-workflow/`、两个专家 Skill、`agents/`、安装器、测试与文档）
- 评审方式：代码审阅 + 自动化测试 + CLI 手工冒烟 + 编码字节级复现 + DSH 运行时代码核对
- 评审结论：**主链路可用，但存在 5 个 P0 级问题**；其中中文编码、subagent 误注入、文档缺 `--host` 会直接导致功能失效或编排卡死
- 说明：评审阶段只读，未修改任何跟踪文件；本报告为唯一新增文件。报告中的行号基于评审时的未提交版本

> 给修复者的阅读顺序：第 0 节（约束）→ 第 2 节（测试结果）→ 第 3 节 P0 清单 → 第 5 节（已确认正常、不要改坏的点）→ 第 6 节（验收标准）。

---

## 0. 修复者须知（先读）

- 仓库根目录即工作区；所有路径相对仓库根目录。
- 运行时依赖：**Python 标准库 only**（无第三方包）；HTML/CSS/JS 离线可用、无 CDN。
- **必须保持 Python 3.8 兼容**（不要用 3.9+ 语法/API，如 `dict | dict`、`str.removeprefix`、`match`）。
- 不要手改生成物：`docs/Architecture.html`、`docs/Features.html`、`examples/demo-output/*.html`、`Prototype.html`。改了 `docs/spec.json` 或模板后，用 renderer 重新生成。
- `SKILL.md` frontmatter 的 `description` 必须 ≤ 500 字符（有测试检查）。
- 保持既有契约稳定：`wc-data` JSON、`spec_hash`、localStorage key、review JSON 字段。
- 测试临时文件放工作区 `.tmp-tests/`（系统临时目录可能被沙箱拒绝）；全局记忆测试用临时 home，不要写真实 `<DSH_HOME>`。
- Windows 下 `.ps1` 受 ExecutionPolicy 限制时使用 `pwsh -NoProfile -ExecutionPolicy Bypass -File ...`；路径含空格要加引号。
- 每个 P0 修复都必须补回归测试；修完后给出：改动文件列表、测试命令与结果、未修项及原因。

---

## 1. 测试环境

| 项 | 值 |
|---|---|
| OS / 终端 | Windows 10 / PowerShell |
| Python | 3.8.0（仓库要求 3.8+） |
| Node | 可用，但评审时未设置 `WC_NODE`（导致 4 个 Node 测试被跳过） |
| pnpm | 不可用；git 可用；`rg` 不可用 |
| DSH | `DSH_PROFILE=desktop`；DSH Host 包 `@deepseek-ai/dsh-agent-loop` 0.2.2-rc.5（用于核对 `agent/pre-step` 契约） |
| 工作区 | 仓库根目录（路径省略） |

评审时工作区已存在 `.programmer-workflow/`（含 5 个 project-context 专题、记忆与环境缓存），`boot` 输出正常。

---

## 2. 测试结果总览

### 2.1 自动化测试

命令：`python tests/run_tests.py`

结果：**132 tests, 1 failed, 1 error, 4 skipped（约 30s）**

| # | 用例 | 结果 | 说明 |
|---|---|---|---|
| T1 | 全量测试套件 | **FAIL** | 见 T1-a / T1-b |
| T1-a | `test_shell_launcher_syntax`（`tests/test_launchers.py:67-77`） | 失败 | 受限环境下 `bash` 启动即报 `couldn't create signal pipe, Win32 error 5`（返回码 3221225794）。属环境不可用，测试应 skip 而非失败 |
| T1-b | `test_post_body_rules`（`tests/test_settings.py:358`） | 偶发 error | 全量跑时 `ConnectionAbortedError`；**单独跑通过**（`python -m unittest tests.test_settings.ServerTests.test_post_body_rules` → OK），判定为测试抖动/就绪竞态 |
| T1-c | 4 个 Node 测试 | skipped | `tests/test_host_plugin.py:12,20` 要求 `WC_NODE`；未设置时 DSH pre-step/新设置面板逻辑**没有自动覆盖** |
| T2 | 新增模块单测 | PASS | `test_orchestration.py`（7）、`test_context_and_prompt.py`（5）、`test_launchers.py`（除 T1-a）、settings 配置相关用例均通过 |

> 注意：`package.json` 的 `prepublishOnly` 会跑同一套测试，因此当前状态下 `npm publish` 会被这个环境相关失败挡住。

### 2.2 手工冒烟

| # | 项目 | 方法 | 结果 |
|---|---|---|---|
| T3 | 编排 happy path | `orchestration init → acquire → observe → result(completed) → review(pass) → status` | **PASS**：`delivered`，`review_round=1` |
| T4 | 编排失败路径 | 两张同文件票，第一张记 `failed` 后查 `status` | **FAIL**：`status=active`、`ready=[]`、`counts={"failed":1,"pending":1}`，第二张永远无法 acquire（PW-04） |
| T5 | 评审与文件漂移 | `delivered` 后从外部改文件，再 `review(pass)` | **FAIL**：仍返回 `pass`、`round=2`，旧证据可以给新文件过审（PW-05） |
| T6 | 中文 `prompt-coach` 编码 | 子进程以 UTF-8 字节喂完整中文 prompt | **FAIL**：被误判 `triggered=true`（详见 PW-01） |
| T7 | Kimi hook 输出编码 | 子进程以 UTF-8 字节喂 prompt，读取 hook stdout | **FAIL**：输出为 GBK 字节，`decode('utf-8')` 失败（PW-01） |
| T8 | 无 `--host` 的文档命令 | 按 `references/*.md` 原样执行 | **FAIL**：`[error] host is not specified`（PW-03） |
| T9 | DSH `agent/pre-step` 契约核对 | 读 DSH 源码 | 契约一致（payload/next/decision 形状正确）；但存在子代理误注入风险（PW-02） |
| T10 | DSH 注入消息渲染 | 读 DSH 客户端源码 | **PASS**：自定义 `source.kind` + `form:'notice'` 被支持，不会破坏 UI/会话（见第 5 节） |
| T11 | 真实工作区 `boot` | `companion.py boot --host dsh --workspace .` | **PASS**：记忆、环境、PROJECT CONTEXT 索引均正常输出 |

---

## 3. P0 问题（本轮必修）

### PW-01 中文 Windows 下话术提示失效：stdin 用 GBK 解码、Kimi hook 用 GBK 输出

**现象**

1. `companion.py prompt-coach` 从 stdin 读 JSON（`skills/programmer-workflow/scripts/companion.py:807` 的 `json.load(sys.stdin)`）。Windows 上 stdin 被重定向时为本地编码（本机 `gbk`），UTF-8 中文变成乱码 → 中文关键词全部匹配不到。
2. `scripts/kimi_prompt_hook.py:32` 直接往 stdout 写中文建议，无 UTF-8 重配置；重定向时为 GBK 字节，Kimi 按 UTF-8 读取会乱码或解码失败。
3. 现有 `configure_stdout` 只处理 stdout/stderr（`skills/programmer-workflow/scripts/lib/common.py:418`），没有 stdin。

**复现（PowerShell）**

```powershell
$g = ".tmp-tests/review-global"
New-Item -ItemType Directory -Force $g | Out-Null
'{"promptCoachEnabled": true, "promptCoachCharThreshold": 100}' | Set-Content "$g/config.json" -Encoding utf8
$env:PROGRAMMER_WORKFLOW_GLOBAL = (Resolve-Path $g).Path

# 按 DSH 插件的方式：以 UTF-8 字节写入子进程 stdin
python -c "import subprocess,sys,json; prompt='# 目标\n修改 a.py 并保持接口\n# 背景\n已有测试，只改该文件\n# 约束\n必须保持输出质量\n# 验收\n运行测试并全部通过\n# 输出\n给出摘要'; p=subprocess.run([sys.executable,'skills/programmer-workflow/scripts/companion.py','prompt-coach','--host','dsh','--workspace','.tmp-tests'],input=json.dumps({'prompt':prompt},ensure_ascii=False).encode('utf-8'),capture_output=True); print(p.stdout.decode('utf-8'))"
```

**实测**：

```json
{"triggered": true, "signals": [], "suggestions": [3 条]}
```

即 0/6 个中文要素被识别（输入被 GBK 解码成乱码），于是给出 3 条“缺目标/缺背景/缺范围”的误报建议；`additional_context` 里的 `'按原文继续'` 同样变成乱码，后续“按原文继续”的跳过判断也会失效。
**期望**：同样结构的中文 prompt 应 `triggered: false`（英文对照 6/6 信号、不触发，已实测）。

**Kimi hook 复现**

```powershell
python -c "import subprocess,sys,json,os; env=dict(os.environ, PROGRAMMER_WORKFLOW_GLOBAL=os.path.abspath('.tmp-tests/review-global')); p=subprocess.run([sys.executable,'scripts/kimi_prompt_hook.py'],input=json.dumps({'cwd':'.','prompt':'请优化一下。'*100},ensure_ascii=False).encode('utf-8'),capture_output=True,env=env); print(p.returncode); print(p.stdout.decode('utf-8'))"
```

**实测**：`p.stdout.decode('utf-8')` 抛 `UnicodeDecodeError`（输出首字节 `A1 A4` 为 GBK 的 `·`）。
**期望**：stdout 是合法 UTF-8，且包含中文建议。

**修复建议（两层都做）**

1. Python 侧：在 `skills/programmer-workflow/scripts/lib/common.py` 增加 `configure_stdio()`（对 `sys.stdin/stdout/stderr` 调 `reconfigure(encoding="utf-8", errors="replace")`，用 `hasattr` 保护），由 `companion.py main()` 与 `scripts/kimi_prompt_hook.py` 调用。
2. 进程环境侧：`dsh-plugin/index.js` 的 `runCompanion` 在 spawn env 中加 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`；`kimi.plugin.json` 的 `UserPromptSubmit` 命令改为 `python -X utf8 ./scripts/kimi_prompt_hook.py`（先确认 Kimi 支持带参命令，否则只靠第 1 层）。
3. 回归测试：`tests/test_context_and_prompt.py` 目前全部用 `io.StringIO` 模拟，测不到真实进程编码。增加 `subprocess.run(..., input=utf8_bytes, capture_output=True)` 的用例：中文结构完整 prompt 不触发；缺陷 prompt 触发且建议是中文；Kimi hook 输出可 `decode('utf-8')`。

**验收**：上述两条复现的“期望”成立；新回归测试通过。

---

### PW-02 DSH 上话术提示会注入到子代理，破坏专家编排

**现象**：`dsh-plugin/index.js:1594` 在插件根 ctx 注册全局 `agent/pre-step` 监听；`userPromptText`（`dsh-plugin/index.js:1535-1540`）只认 `role==='user' && source.kind==='user'`。DSH 给 spawn 子代理投递首条任务时使用的正是 `source: { kind: 'user' }`（`@deepseek-ai/dsh-subagent/src/manager.ts:411`），因此启用话术提示后，**长委派 prompt 会被注入“不要开始执行，先向用户确认”的提示**；worker 无法向用户提问，只能返回/失败 → 编排卡死或返回 UNRESOLVED。

**证据**：DSH 事件契约 `agent/pre-step` 的 `messages` 来自 `inbox.claim(...)`（`@deepseek-ai/dsh-agent-loop/src/agent.ts:293,303`），子代理首条任务同样走这条路径。本项基于 DSH 源码核对，**未在真实 subagent 运行中实测**，修复后必须补测试。

**修复建议**：`promptCoachPreStep` 开头跳过子代理，例如：

```js
const header = payload.agent && payload.agent.session && payload.agent.session.header
if (!header || header.origin === 'subagent' || (header.delegationDepth || 0) > 0) return next()
```

保持 fail-open；如 DSH 版本没有这些字段，改用等价的子代理判定，并在注释里写明依据。

**回归测试**：`tests/host_plugin_test.mjs` 的 event handler 用例增加“agent 带 `session.header.origin='subagent'`”场景，断言不追加消息、`next` 只调用一次；普通会话场景保持现有断言。

**验收**：人为构造子代理会话时无注入；普通会话行为不变。

---

### PW-03 文档与两个专家 Skill 的命令缺 `--host`，worker 照抄必失败

**现象**：未设置 `PROGRAMMER_WORKFLOW_HOST` 时，按文档执行会得到 `[error] host is not specified ...`（实测 `python skills/programmer-workflow/scripts/companion.py orchestration status --workspace . --run r-xxxx` → exit 2）。DSH 宿主进程不会给模型 shell 设置该环境变量，因此所有未带 `--host` 的命令都会失败；worker 取锁失败 → 返回 `UNRESOLVED`。

**需要修改的位置**

| 文件 | 行 |
|---|---|
| `skills/programmer-workflow/references/orchestration.md` | 46（init）、64-70（status/acquire/observe/result/review/recover） |
| `skills/programmer-workflow/references/context.md` | 12（init）、31-33（upsert/check/affected） |
| `skills/programmer-code-editor/SKILL.md` | 19（acquire）、37（observe） |
| `skills/programmer-docs-editor/SKILL.md` | 17（acquire）、34（observe） |

**修复建议**：命令统一写 `--host <dsh|kimi>`（worker 由 Lead 在工单里带上宿主），并在 `orchestration.md`/`context.md` 顶部说明“宿主不是从 cwd 推断的”。可同时在工单返回契约里要求 worker 回显 host。

**防回归**：`tests/test_manifests.py` 增加静态检查：`skills/**/*.md` 中含 `companion.py orchestration|context` 的命令行必须包含 `--host`。

**验收**：照文档逐条执行不再出现 host 错误；静态测试通过。

---

### PW-04 一张票失败后 run 卡死：下游永远 pending，无 abandon/收尾动作

**现象（实测 T4）**：两张写同一文件的票，第一张 `acquire` 后记 `failed`，再查状态：

```text
STATUS=active READY=[] COUNTS={"failed":1,"pending":1}
python companion.py orchestration acquire --run <id> --ticket two   # -> [error] ticket is not ready: two
```

**根因**

- `ready_tickets` 只认依赖 `completed`（`skills/programmer-workflow/scripts/lib/orchestration.py:262-271`）；
- run 状态只在“全部票 terminal”时才更新（`orchestration.py:467-469`），失败票据的下游永远 pending，所以状态一直 `active`；
- `record_review` 要求全部 completed（`orchestration.py:480-481`），无法用 review 收尾；
- 没有 `abandon/cancel/reopen` 动作；`recover` 要求该票当前仍持有锁，未 acquire 过的 pending 票无法用它收尾。

**修复建议**

1. 任一张票进入 `failed/unresolved` 时，把它（传递地）下游票标记为 `blocked`；`status` 输出 `blocked` 列表。
2. run 状态：只要“有 terminal 非 completed 的票且没有 ready 票”，就置 `blocked`。
3. 新增 `orchestration abandon --workspace . --run <id> [--ticket <id>] [--reason ...]`：要求 `--confirm-stopped`；标记未完成票、释放相关锁、队列出队，写审计事件；run 级 abandon 直接终止整次 run。
4. `status` 增加 `next_action`（如 `create a new run` / `recover ticket` / `review`）。

**回归测试**：`tests/test_orchestration.py` 增加“失败依赖 → run=blocked + 下游 blocked”“abandon 后锁清空”“abandon 后可新建 run 并成功 acquire 同文件”。

**验收**：失败后状态不再显示 active；可明确放弃并清理锁；新 run 不被旧状态阻塞。

---

### PW-05 “一次返工”没有闭环，评审不校验当前文件哈希

**现象（实测 T5）**：run 已 `delivered` 后从外部改文件，再次 `review` 仍返回 `pass`（`round=2`）。因为 `record_review`（`orchestration.py:473-502`）只读取 `results/*.json` 里的 checks，不重算 `actual_files` 当前哈希；同时 NEEDS_CHANGES 之后没有可 acquire 的 pending 票（全部 completed），所谓“有界返工”无法用同一套锁/证据流程执行，只能手工改文件再复评。

**修复建议**

1. `record_review` 前逐个 result 重算 `actual_files` 的 sha256，与 `result.hashes` 不一致则报错：`files changed after result recording; re-run the affected tickets`。
2. 新增 `orchestration reopen --workspace . --run <id> --ticket <id>`：把票重置为 `pending`（保留 attempts，把旧 `results/<ticket>.json` 移到 `results/history/`），使 NEEDS_CHANGES 可以走 acquire→修改→result 的正常流程；受 `agentOrchestrationMaxReworkRounds` 限制。
3. 对已 `delivered` 的 run 再调用 review 时要求显式 reopen，避免“旧证据过审”。

**回归测试**：漂移 → review 报错；reopen → acquire → result → review 通过；超过返工上限 → blocked。

**验收**：无法用旧证据给新文件过审；返工有可追踪的票与锁。

---

## 4. P1 问题（建议本轮一并修）

### PW-06 遗留锁不可发现，错误信息缺 run_id

- 锁状态在工作区级目录共享（`orchestration.py:242` 的 `_lock_root`），被放弃的 run 留下的 owner 文件会永久阻塞新 run。
- `orchestration.py:320` 报错只显示 `file is locked by <ticket>: <path>`，不带 run_id；也没有列举/清理锁的命令。
- 建议：新增 `orchestration locks --workspace`（path、run、ticket、acquired_at、age）与 `--clear --run <id>`；错误信息补 run_id；可选 TTL 配置与 `status` 提示。

### PW-07 三个设置项没有消费者

- `agentOrchestrationMode`（off/adaptive/always）只存不读：`boot` 的 `workflow` 块（`skills/programmer-workflow/scripts/lib/memory.py:602-612`）没有它，CLI 也不输出 → 模型无法得知，`off` 实际关不掉。
- `projectContextAutoUpdate` 只出现在 config/UI/文档，没有任何代码读取。
- `lead/reviewer/escalation` 路由只有 `orchestration route --role` 能取；review 步骤不校验 reviewer 路由；`should_escalate`（`orchestration.py:505`）没有对应命令，是死代码。
- 建议：`boot` 的 workflow 增加 `orchestration: {mode, maxWorkers, maxReworkRounds}`（不含路由凭据）；文档要求 review 前执行 `orchestration route --role reviewer`（或由 `review` 内部校验）；`projectContextAutoUpdate` 要么实现可观察行为，要么从 UI/spec/文档删除；`should_escalate` 接成 `orchestration escalate` 或删除。

### PW-08 话术提示每个用户回合都 spawn 一次 Python

- `dsh-plugin/index.js:1549-1565`：拿到 prompt 后直接 spawn `prompt-coach`，阈值判断在 Python 内；启用后**每个用户回合**都 spawn（8s 超时），短输入也一样。Python 不在 PATH 时静默返回，没有任何日志。
- 建议：JS 里先做 `prompt.length < config.promptCoachCharThreshold` 短路；spawn 失败首次 `console.warn` 一次（去重），其余 fail-open。

### PW-09 `boot` 每次哈希全部证据文件，规模一大就变慢

- `boot_payload`（`memory.py:581-584`）调用 `context.boot` → `context.check`（`skills/programmer-workflow/scripts/lib/context.py:135-151`）对每个专题的每个证据文件做 SHA-256，启动成本随专题×文件线性增长。
- 建议：manifest 的证据条目记录 `size` + `mtime_ns`，`check` 命中则跳过哈希；提供 `context check --full` 强制全量；对超大证据文件给出警告或跳过。

### PW-10 `context upsert` 不校验证据文件存在

- `context.py:98-109` 只做路径安全校验；不存在文件写入 `hash=None` 后，`check` 的 `None == None` 不算 stale，删除/重命名证据也不会提示。
- 建议：upsert 要求 `is_file()`；check 对缺失证据报 stale（reason: missing）；补测试。

### PW-11 安装面与角色文件接线不一致

- `install.ps1:253`、`install.sh:274`：只有 `dsh`/`kimi` target 安装两个专家 Skill；`-Targets project`（本仓库文档推荐的项目级安装）不装 → 项目级安装后编排缺 Skill。
- `agents/code-worker.md`、`agents/docs-worker.md`、`agents/reviewer.md` 没有被 `kimi.plugin.json` 引用（manifest 无 agents 字段），安装器也不复制；Kimi 是否自动发现插件根 `agents/` 未在仓库内得到验证。这些文件可能“看起来有角色、实际不生效”。
- 建议：所有支持编排的安装 target（至少 `project`、`dsh`、`kimi`）都装专家 Skill；确认 Kimi 的 agent 发现机制——有 manifest 字段就补上并加测试，否则删除 `agents/` 或改由 Skill 承载。

### PW-12 测试门禁与版本

- `test_shell_launcher_syntax`（`tests/test_launchers.py:67-77`）应在 `sh` 不可用/受限时 skip（先探测 `sh -c true` 或识别 `Win32 error 5`/返回码 3221225794），而不是失败。
- `test_post_body_rules` 全量跑偶发连接中断：服务启动后加就绪等待、一次重试或提高超时。
- 4 个 Node 测试需 `WC_NODE`：建议测试脚本自动探测 PATH 中的 `node`，或在文档写明 `$env:WC_NODE='node'`；否则新 pre-step 逻辑无自动覆盖。
- 版本：`package.json:3`、`VERSION`、`kimi.plugin.json:3`、`.claude-plugin/plugin.json:3` 仍为 `0.1.1`，而 `CHANGELOG.md` 是 Unreleased。发布前统一升版本，并重新生成文档（若 spec 有改动）。

---

## 5. 已确认正常、修复时不要改坏的点

1. **DSH 注入方式是正确的**：`dsh-plugin/index.js:1575` 的 `source: { kind:'programmer-workflow-prompt-coach', form:'notice', summary }` 与 DSH 的扩展机制一致——DSH 客户端对未知 `source.kind` 有降级渲染（`@deepseek-ai/dsh-client-ui-chat/.../event-projection.ts` 的 `contextProducer`/`contextForm`，`form:'notice'` + `summary` 渲染为 notice）。不要改成普通 user 文本或 `role:'developer'`。
2. **`agent/pre-step` 的 `messages` 是“本轮 claimed 的 inbox 消息”**，不是全历史、也不是每个 step 都带用户原话；因此注入天然是“每用户回合最多一次”。不要改成在 `step` 层每步注入。
3. **编排正常路径**（init/acquire/observe/result/review）、多文件取锁失败回滚、`release --expected` 哈希校验、`completed` 必须全部检查 pass：评审实测通过。
4. **关闭话术提示时 hook 透明**：`next()` 只调用一次，不增加消息。
5. **记忆预算、`memory audit/compact`、`context` 专题、`boot` 输出**：真实工作区实测正常（5 个专题、无 stale）。
6. **`configure_stdout` 对 stdout/stderr 的 UTF-8 处理**是对的，PW-01 只缺 stdin 与 Kimi hook 的输出。

---

## 6. 修复顺序与验收标准

**建议顺序**：PW-01 → PW-02 + PW-08（同一文件）→ PW-03 → PW-04 + PW-05（状态机）→ PW-06/07/09/10/11 → PW-12。

**完成定义（Definition of Done）**

1. `python tests/run_tests.py` 0 failed / 0 error；设置 `$env:WC_NODE='node'` 后 4 个 Node 测试通过。
2. 新增回归测试：PW-01（子进程 UTF-8 双向）、PW-02（子代理不注入）、PW-03（文档命令静态检查）、PW-04（失败→blocked + abandon）、PW-05（漂移拒绝 + reopen 返工）。
3. 文中所有复现命令的“期望”成立。
4. 未触碰第 0 节约束；生成物未手改。
5. 输出：改动文件列表、测试命令与输出摘要、未修项及原因。

**禁止事项**

- 不要用第三方依赖、不要破坏 Python 3.8 兼容；
- 不要为绕过问题自行放宽 `record_result`/`record_review` 的机械证据要求；
- 不要在测试里写真实 `<DSH_HOME>`/`<KIMI_HOME>`（使用临时 home/`PROGRAMMER_WORKFLOW_*` 覆盖）；
- 不要提交 `.tmp-tests/`、`__pycache__`、`.programmer-workflow/`。

---

## 附录 A：评审时用到的关键证据位置

| 主题 | 位置 |
|---|---|
| 话术提示 CLI 读 stdin | `skills/programmer-workflow/scripts/companion.py:807` |
| stdout 重配置（缺 stdin） | `skills/programmer-workflow/scripts/lib/common.py:418` |
| Kimi hook 输出 | `scripts/kimi_prompt_hook.py:32` |
| DSH pre-step 注入与注册 | `dsh-plugin/index.js:1535-1580`、`:1594` |
| 编排票就绪/状态 | `skills/programmer-workflow/scripts/lib/orchestration.py:262-290`、`:467-469` |
| 评审机械门禁 | `orchestration.py:473-502` |
| 锁目录与锁冲突报错 | `orchestration.py:242`、`:320` |
| 死代码/未接线 | `orchestration.py:505`（`should_escalate`）、`memory.py:602-612`（workflow 块）、`common.py:160-161` |
| 安装器专家 Skill | `install.ps1:253`、`install.sh:274` |
| 测试弱点 | `tests/test_launchers.py:67-77`、`tests/test_settings.py:358`、`tests/test_host_plugin.py:12,20` |
| 版本号 | `package.json:3`、`VERSION`、`kimi.plugin.json:3` |

## 附录 B：评审时的测试输出摘要（关键行）

```text
Ran 132 tests in 29.770s

FAILED (failures=1, errors=1, skipped=4)

FAIL: test_shell_launcher_syntax (test_launchers.SettingsLauncherTests)
AssertionError: 3221225794 != 0 : bash.exe: *** fatal error - couldn't create signal pipe, Win32 error 5

ERROR: test_post_body_rules (test_settings.ServerTests)
ConnectionAbortedError: [WinError 10053] 你的主机中的软件中止了一个已建立的连接。
（该用例单独运行：Ran 1 test ... OK）
```


---

## 7. 修复结果（2026-11-22）

- **PW-01 已修复**：`configure_stdio()` 统一 stdin/stdout/stderr UTF-8；Kimi hook 使用 UTF-8 模式；DSH 子进程设置 `PYTHONUTF8/PYTHONIOENCODING`。真实 UTF-8 字节子进程测试通过。
- **PW-02 已修复**：DSH pre-step 对无有效主会话 header、`origin=subagent` 或 `delegationDepth>0` 直接跳过；普通主会话行为不变。
- **PW-03 已修复**：references 与两个专家 Skill 的 orchestration/context 命令全部显式包含 `--host`，并有静态防回归测试。
- **PW-04 已修复**：失败依赖传播 `blocked`；run 状态与 `next_action` 可观察；新增 `abandon`，需 `--confirm-stopped`，清理锁和队列并写审计事件。
- **PW-05 已修复**：新增 `reopen` 和历史结果归档；评审拒绝 delivered 重评与外部文件漂移。同文件多工单使用 base/final 哈希链验证，最后写者必须匹配当前文件。
- **PW-06 已修复**：新增 `orchestration locks` 和按 run 清理；锁冲突错误包含 run/ticket。
- **PW-07 已修复**：boot 暴露编排模式、并行/返工上限、非敏感默认模型路由与 `projectContextAutoUpdate`；code/docs 默认模型写入工单，complex 可使用 escalation，reviewer 路由可核对，escalate 命令已接线。
- **PW-08 已修复**：DSH 在 JS 中先跳过短输入与子代理；进程失败只警告一次并 fail-open。
- **PW-09 已修复**：证据记录 size/mtime_ns/SHA-256，元数据不变时跳过哈希；`context check --full` 强制全量。
- **PW-10 已修复**：upsert 拒绝不存在的证据，check 将删除/重命名证据标为 missing/stale。
- **PW-11 已修复**：project/dsh/kimi 安装目标均包含专家 Skill；Kimi manifest 显式声明 `agents: ./agents/`。
- **PW-12 已处理**：测试入口自动探测 Node；受限 shell 启动会 skip；post-body 测试在全量套件中通过。版本号不在本次功能修复中升级，留待正式发布统一处理。

验证：`python tests/run_tests.py` → **140 tests, OK**（Node 自动探测后宿主契约测试不再跳过）；`docs --check` 与 renderer 通过；`git diff --check` 通过。

边界：DSH 子代理跳过通过事件契约测试验证，未声称完成真实跨模型子会话端到端测试。
