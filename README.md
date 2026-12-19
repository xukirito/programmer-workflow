# 程序员工作流 / Programmer Workflow

[English](README.en.md) | 中文

把长对话里容易丢失的工作流，沉淀成**可检查、可回滚、可评审**的外部状态。

一个可安装到 DeepSeek Harness、Kimi Code、CodeBuddy、Claude Code、Cursor、Codex 等宿主的
Agent Skill / Plugin：记忆审批、Plan / Full authority、卡壳升级、带日志的调试闭环、离线工程文档
和设计原型。

[![version](https://img.shields.io/badge/version-0.2.3--preview-orange)](CHANGELOG.md)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![python](https://img.shields.io/badge/python-3.8%2B-blue)](skills/programmer-workflow/scripts/companion.py)
[![hosts](https://img.shields.io/badge/hosts-DSH%20%7C%20Kimi%20%7C%20CodeBuddy%20%7C%20Claude%20%7C%20Cursor%20%7C%20Codex-informational)](#适配情况)

> **当前是 v0.2.3 测试版。** DSH 可直接从 GitHub 根目录安装；Kimi 使用官方 `/plugins install`。本次更新内容（中文）见 [docs/Release-Notes-0.2.3.md](docs/Release-Notes-0.2.3.md)。
> 配置字段、HTML 评审契约、DSH Client bundle 和迁移脚本仍可能调整；
> 不建议直接用于不可回滚的生产操作。真实宿主的迁移尚未由本插件验证，
> 详见[适配情况](#适配情况)与 [docs/Migration.html](docs/Migration.html)。

## 这是什么

长对话里，Agent 经常忘记三件事：用户已经确认过的规则、上一轮为什么卡住、以及这个工程到底长什么样。
Programmer Workflow 把这些状态放到对话之外：

- **记忆有完整生命周期**：启动只读 active，新任务按需 `memory recall`；明确记住、持久决策、重复证据和交接前形成候选，推断只进 `proposed`。合并归档必须审核，不按时间自动删除。
- **三种执行路径 + 动态专家**：`direct` 保持当前 Agent，`single_delegate` 只派一个有界子 Agent，`run` 用于至少两个可分离工单。Lead 固定跟随当前会话模型；routine/complex 路由留空时继承当前会话，显式模型请求未配置时透明回退，不冒充请求模型。完整 run 保留同文件锁和一次最终语义评审。
- **工程质量约束始终生效**：所有代码任务都检查骨架、公开契约、依赖方向、状态不变量、资源所有权和验证；显式设计任务或 `design_signals` 命中公开契约、跨模块、状态机、并发、资源生命周期、扩展点时，分诊强制附带 `maintainability.md`，不因精简上下文省略。
- **工程摘要快速接手**：架构、功能、硬件、协议、SDK/API 专题带证据哈希；启动只读短索引，验证后只更新受影响专题。
- **可选智能话术提示**：结构完整的多需求长文直接执行；只有目标或高风险边界不清才暂停，非阻塞建议继续任务。支持手动检查任意长度，不自动改写、不保存原文。
- **工作区产物可整理**：Source/Runtime/Install 分离，新计划、日志和原型默认进入 `.programmer-workflow/`；`workspace audit/tidy` 默认 dry-run，哈希回滚，默认每 7 天仅在发现候选时提醒。
- **先计划再执行**：`workflowMode=plan` 时先生成 `plan.md` / `plan.html`，用户回复“执行”后才动项目；
  `full-authority` 只跳过例行批准，破坏性操作仍然确认。
- **完整问询与卡住升级**：复杂需求一轮问全，不设轮内问题上限；结构化工具容量不足时使用同一轮文本问卷。重复说“修改不对/方向错了”等计入失败，达到阈值后停止同方向试错并给出方向选择。
- **调试可回溯**：统一加带 ticket 的日志、捕获输出、生成 `TRIAGE.md`，一次只验证一个假设。
- **环境不重复试错**：首次 `env probe` 把本机 OS、shell 和已安装命令写入工作区缓存；`run` 在真正执行前检查，
  缺失时直接给替代，跨系统只输出目标命令。
- **截图交给大模型识别**：`/screenshot` 或 `/截图` 捕获指定软件或屏幕并复制 PNG；
  Agent 用大模型自身的视觉能力读取文字，不调用 Windows OCR 或 Tesseract。
- **DSH 余额与真实用量**：两行显示官方余额、今日/近7日 tokens；悬停/聚焦查看钱包和请求数，主卡跳转官方完整用量，独立按钮刷新。用量来自本机会话记录，缓存只有计数，关闭时不扫描。
- **文档和原型可评审**：`Architecture.html`、`Features.html`、`Prototype.html` 都是离线单文件 HTML。源码与工程文档归 code skill；docs skill 处理 Word/Excel/PowerPoint，支持宿主后端和移植的 Anthropic 后端，首次生成 A、后续原子更新同一 A。

整个核心包只依赖 Python 标准库与浏览器。Office 本地后端使用隔离的可选 Python/Node 包及 Pandoc、LibreOffice、Poppler；`office doctor` 检查，`office prepare` 永远只给 dry-run，未经批准不安装。

## 功能一览

| 能力 | 入口 | 产出 |
|---|---|---|
| 用户 / 工作区记忆 | `memory`、`memory recall`、`boot`、`remember` 或任务事件触发 | `memory/MEMORY.md` + `memory.json`；候选审核、`audit/compact` 归档 |
| 三种执行路径与动态专家 | `orchestration triage`；DSH/Kimi 设置 | direct / single_delegate / run、透明模型回退、同文件锁、一次评审 |
| 工程上下文摘要 | `context init/upsert/check/affected` | `context/INDEX.md` + 架构/功能/集成专题与证据哈希 |
| 智能话术与记忆提醒 | `promptCoachEnabled`、`memoryNudgeEnabled`、`prompt-coach --manual` | 本地建议与协议提醒；不保存原文 |
| 工作区整理与反馈 | `workspace audit/tidy/rollback`、`feedback summary/export` | dry-run 清单、哈希回退、脱敏结构化汇总 |
| Plan / Full authority | 设置页 `workflowMode`、`plan` 命令 | `.programmer-workflow/plans/plan.md` 或 `plan.html` |
| 卡壳恢复 | 对话触发、`stall` 命令 | 方向选项 + 计数状态 |
| 调试与日志分诊 | `run`、`triage`、`env check` | `.programmer-workflow/logs/<label>/combined.log`、`TRIAGE.md` |
| 环境预检与缓存 | `env probe`、`env check`、`boot` | `.programmer-workflow/environment.json` + 工作区记忆 |
| 截图 / 大模型识别 / 剪贴板 | `/screenshot`（DSH 直命令）、`/截图`（Kimi/对话触发）、`screenshot` 命令 | 截图 PNG + 剪贴板图片 + 模型识别文本 |
| DSH 余额与用量 | 设置 → 余额显示 | 两行账户卡 + 悬停摘要 + 官方用量跳转 + 增量计数缓存 |
| 架构 / 功能文档 | `docs` 命令或“总结架构” | `docs/Architecture.html`、`docs/Features.html` |
| Office 文档 | `office doctor/begin/finish/status`、宿主 Office Skill | DOCX/XLSX/PPTX、同一 A 文件、隐藏备份与分级验证 |
| UI / 美术 / 模型原型 | `prototype` 命令或“先做个原型” | `Prototype.html` |
| 插件 / 运行数据迁移 | DSH 设置页、`migrate-plugin` 命令 | 迁移脚本、回滚脚本、状态与校验 |

## 适配情况

“支持”指代码路径已实现并有契约/临时目录测试；“已验证”指在真实宿主数据上执行过。
本仓库不会把“有脚本”写成“已由本插件验证”。

| 宿主 | 安装入口 | 插件数据根（默认） | 设置页面 | 运行数据迁移 | 验证程度 |
|---|---|---|---|---|---|
| **DeepSeek Harness** | `dsh plugin --profile web add github:xukirito/programmer-workflow`（或根目录 `add .`） | `<DSH_HOME>/programmer-workflow`（默认 `~/.dsh/...`） | 有（设置 → 程序员工作流） | 内置 migrate + rollback（第二阶段） | 根包安装已应用；临时目录 + 契约测试；真实迁移未验证 |
| **Kimi Code** | `/plugins install` 或 `install.ps1 -Targets kimi` | `<KIMI_HOME>/programmer-workflow`（默认 `~/.kimi-code/...`） | 有（`/programmer-workflow:settings` 或启动器打开本地页） | 需要自行配置同时含 migrate + rollback 的工具目录 | 本地服务 + Chromium 端到端；真实 Kimi 会话未验证 |
| **CodeBuddy** | 项目级 `.codebuddy/skills` + `CODEBUDDY.md` | `<CODEBUDDY_HOME>/programmer-workflow`（默认 `~/.codebuddy/...`） | 本地页可切换（`--host codebuddy`） | **未适配** | 安装器与清单测试；端到端未验证 |
| **Claude Code** | `install.ps1 -Targets claude` / `.claude-plugin` | `~/.claude/programmer-workflow` | 无 | **未适配** | 清单与安装测试；插件市场方式未验证 |
| **Cursor** | `install.ps1 -Targets cursor` | `~/.cursor/programmer-workflow` | 无 | **未适配** | 安装路径与 Skill 发现测试 |
| **Codex** | `install.ps1 -Targets codex` | `~/.codex/programmer-workflow` | 无 | **未适配** | 安装路径与 Skill 发现测试 |
| **通用 / 其他 Agent** | `.agents/skills` + `AGENTS.md` 自举块 | `~/.programmer-workflow`（`--host generic`） | 无 | **不提供** | 临时目录测试 |

补充说明：

- 更细的安装页（含复制按钮和三端对照）：[docs/Install.html](docs/Install.html)。
- **DSH 版本**：在 `0.2.2-rc.1`（Windows 桌面版）上验证了根包安装、Host 路由、`/screenshot` 命令注册和余额条 slot。
  DSH 升级后若 Client 加载协议变化，设置页可能不出现；先在 DSH 的插件页看同步错误，再重新安装根包。
- **操作系统**：DSH 桌面端当前以 Windows 安装包为主；`install.sh` 覆盖 macOS / Linux 上的 Skill 安装。
  截图支持 Windows 与 Linux 图形会话；Linux 需要 `grim`/`gnome-screenshot`/`spectacle`/`scrot` 之一，复制图片还需要 `wl-copy` 或 `xclip`。识别不依赖本机 OCR。
  Windows 上 `.ps1` 受 ExecutionPolicy 限制时，用 `powershell -NoProfile -ExecutionPolicy Bypass -File ...`。
- **Python**：3.8+。没有 Python 时，Skill 的文本协议仍可阅读，但记忆、调试、文档和原型命令无法运行；
  不要假装命令执行成功。
- **数据隔离**：每个宿主有独立数据根，不共享记忆，也不会从非 DSH 宿主回退到 `~/.dsh`。
  宿主隔离前留下的 `~/.workflow-companion` 只能用设置页/CLI 做一次性、显式导入，导入后各自独立。
  **DSH 记忆（`<DSH_HOME>/programmer-workflow`）不会被 Kimi/CodeBuddy 等宿主发现或导入，也不能用 `--source` 指向该路径绕过**；旧文件原样保留，不会丢失。需要迁移时，在 DSH 内导出并人工审核后，在目标宿主建立独立记忆。

## 快速开始

### 前置条件

- 一个支持的 Agent / 编辑器（推荐先试 DeepSeek Harness）。
- Python 3.8+（Windows 安装时勾选 `Add Python to PATH`）。
- Git（下载仓库、更新插件）。
- DSH 插件额外需要 DSH 桌面版；Node.js 只用于可选的 `node --check` 静态检查。

### 方式 A：DeepSeek Harness（推荐，默认安装方式）

DSH 0.2+ 可以直接从 GitHub 安装根目录包，和 `dsh-plugin-whale-pet` 一样，不需要先手动
复制 Skill 或安装本地组合包：

```powershell
dsh plugin --profile web add github:xukirito/programmer-workflow
```

安装后重启 `dsh web`（或桌面端）。包内包含 Skill、Host/Client 插件和 `cordis.patch.yml`；
Host 首次加载时会把内置 Skill 复制到 `<DSH_HOME>/skills/programmer-workflow`（已存在则保留，
便于 `install.ps1` 的受管更新）。随后出现 **设置 → 程序员工作流**。

如果要在 DSH 图形界面的 **插件 → 添加插件** 里只输入裸包名
`dsh-plugin-programmer-workflow` 安装，该包必须先在 npm registry 上发布；DSH 会把裸名交给 pnpm
解析，未发布时返回 404。发布一次后即可这样安装：

```powershell
npm login
npm publish --access public
```

完整步骤见 [docs/Publish-NPM.md](docs/Publish-NPM.md)。未发布前仍可使用上面的 GitHub 地址或本地根目录安装。
`dsh-programmer-workflow` 是另一个名字，当前包名是 `dsh-plugin-programmer-workflow`。

也可以从本地源码安装（在仓库根目录执行，不是 `dsh-plugin` 子目录）：

```powershell
dsh plugin --profile web add .
```

更新 / 卸载：

```powershell
dsh plugin --profile web update dsh-plugin-programmer-workflow
dsh plugin --profile web remove dsh-plugin-programmer-workflow
```

如果之前装过旧的 `@local/programmer-workflow` 本地组合包，先卸载旧包再安装新包，避免同一个
loader entry 被两个包同时声明。

`install.ps1` 仍然可用，适合需要同时写入 `~/.dsh/AGENTS.md` 受管启动块或做离线安装的场景：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets dsh -HostId dsh -Bootstrap
```

### 方式 A2：验证

```powershell
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" doctor --host dsh --workspace .
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" boot --host dsh --workspace .
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" env probe --host dsh --workspace .
```

`boot` 会读回工作区环境缓存；`env probe` 只探测一次并写入工作区记忆。

> `install.ps1` 默认把 Skill 复制到 `~/.dsh/skills/programmer-workflow`，并只更新
> `~/.dsh/AGENTS.md` 中带标记的受管块；已有 Skill 目录默认跳过，`-Force` 会先备份。
> 先看会改什么可以加 `-DryRun`。

### 方式 B：Kimi Code

在 Kimi Code 中执行 `/plugins install`，指向本仓库根目录；插件会加载 Skill、系统提示和 `/` 命令。

**本地源码更新后必须重新安装该目录**：Kimi 会把本地目录复制到 `plugins/managed/programmer-workflow`，
之后运行的是这份副本。仅重启 Kimi Code 不会同步源码改动。请在插件管理页重新添加同一个本机目录
（必要时先在“更多操作”中卸载旧记录，再添加），确认详情页版本已从旧版变为当前版本，再新建会话。
也可以在聊天输入框执行 `/plugins install <仓库根目录>` 更新；这不是在 CMD 中执行。

### 进入配置页的两种方法

**方法 1：命令入口**

在 Kimi Code 的聊天输入框（不是 CMD）输入 `/programmer-workflow:settings` 并发送，Agent 会启动并打开
本地配置页。熟悉终端时，也可以直接使用下方“方式 B2”的 `companion.py settings ... --open` 命令。

**方法 2：启动器（Windows / Linux，不消耗模型额度）**

用文件资源管理器打开下列任一位置，双击 `Open-Settings.vbs`：

- 源码安装目录：`<仓库根目录>\Open-Settings.vbs`。
- Kimi 安装副本：`<KIMI_HOME>\plugins\managed\programmer-workflow\Open-Settings.vbs`；
  默认 `<KIMI_HOME>` 为 `%USERPROFILE%\.kimi-code`，自定义安装位置以实际目录为准。

VBS 会依次尝试 `py -3`、`python`、`python3`，等待服务就绪后直接打开本地配置页；已有服务会复用。
不需要输入命令、不经过模型，也不会显示命令行窗口。请保留启动器与插件目录的相对位置，不要单独移动文件。

如果 VBS 仍失败，双击同目录的 `Open-Settings.cmd` 查看详细错误。Linux 运行 `./Open-Settings.sh`
（或 `sh Open-Settings.sh`）；两个脚本会复用已有服务，否则以前台方式启动服务并打开默认浏览器。
它们只启动现有 Python 设置页，仍需本机安装 Python 3.8+。

Kimi 插件详情主页只指向项目仓库，不再直接打开固定端口的设置页。请使用启动器或设置命令，避免旧服务绕过 schema 校验。

也可以只用安装器：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets kimi -HostId kimi -Bootstrap
python "$env:USERPROFILE\.kimi-code\skills\programmer-workflow\scripts\companion.py" doctor --host kimi --workspace .
```

Kimi 的插件数据根是 `~/.kimi-code/programmer-workflow`，**不是** DSH 的 `.dsh`。

`hooks.SessionStart` 只是可选的服务预启动机制，不是需要你操作的入口。Kimi 的“更多操作”菜单没有
插件自定义配置项；自定义插件详情也可能不显示主页链接，因此 Windows 直接使用上面的双击启动器。

### 方式 B2：本地设置页（Kimi Code / CodeBuddy / DSH）

Kimi 没有 DSH 的 `settings.section`，所以插件复用同一套 Python 配置能力，由
`/programmer-workflow:settings` 命令启动一个只监听 `127.0.0.1` 的本地页面：

```powershell
# Agent 用后台任务运行；<skill> 是当前实际加载的 Skill 目录
python "<skill>/scripts/companion.py" settings --host kimi --workspace . --open
```

- 通过 `/plugins install` 安装时，运行的是 `plugins/managed` 下的插件副本；命令让 Agent
  从已加载的 Skill 定位 CLI，**不要写死** `~/.kimi-code/skills`。
- 页面默认选中启动时的宿主，也可以切换 DeepSeek Harness / Kimi Code / CodeBuddy；
  每次 API 请求都显式带 host，未知 host 返回 400，不会回退到 DSH。
- 配置写入 `<host-home>/programmer-workflow/config.json`；保存失败会返回具体字段错误，
  不会静默替换成默认值。
- 页面只**准备**迁移/回滚脚本，不会执行迁移、回滚或外部 batch 文件。
- 服务用 `--port 0` 选择随机空闲端口；停止时结束该后台任务（或按 Ctrl+C）即可，
  不会删除配置、记忆或迁移状态。

### 方式 C：CodeBuddy / Claude Code / Cursor / Codex

```powershell
# CodeBuddy：项目级 Skill + CODEBUDDY.md
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets codebuddy -ProjectRoot "F:\work\my-app" -Bootstrap

# Claude Code
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets claude -HostId claude -Bootstrap

# Cursor / Codex
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets cursor -HostId cursor -Bootstrap
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 `
  -Targets codex -HostId codex -Bootstrap
```

macOS / Linux 使用 `install.sh`：

```bash
./install.sh --target dsh --host dsh --bootstrap
./install.sh --target project --project ~/code/my-app --host generic --bootstrap
```

### 验证安装

```powershell
# 人看的检查：Python、模板、数据根、宿主 CLI、已安装目标
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" doctor --host dsh --workspace .

# 机器可读的迁移/插件状态
python "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py" migrate-plugin status --host dsh --json
```

设置页会分别展示应用数据、插件数据、工作区数据和两个迁移阶段；不要用“整个 `.dsh` 是 Junction”
推断插件迁移已经完成。

## 怎么用

安装后不需要记命令，直接用自然语言触发：

- **记住一件事**：“记住：这个项目用 pnpm，不要用 npm。”
  Agent 会先给出候选记忆和证据；你确认后才进入 `active`，并可随时用 `memory forget <id>` 删除。
- **打开设置**：“打开程序员工作流设置。” 在 Kimi / CodeBuddy 下会运行 `/programmer-workflow:settings`，
  启动本地设置页并打印访问 URL。
- **先给方案**：“先给方案，不要改代码。” 在 `plan` 模式下会生成 `plan.md` / `plan.html`。
- **卡住了**：“试了三轮还是不对，别猜了。” 会触发卡壳升级，给出四个方向让你选。
- **调试**：“加日志定位这个 500，然后跑一遍。” 会走 `run` + `triage` 闭环。
- **总结工程**：“总结一下这个工程的架构和功能。” 会生成 `docs/Architecture.html`、`docs/Features.html`。
- **做ui原型**：“先给设置页做两个视觉方向。” 会生成 `Prototype.html`，可切换方向并导出评审 JSON。

常用 CLI：

```powershell
$CLI = "$env:USERPROFILE\.dsh\skills\programmer-workflow\scripts\companion.py"

python $CLI boot --host dsh --workspace .
python $CLI memory review --host dsh --scope all
python $CLI docs --host dsh --spec docs/spec.json --out docs
python $CLI prototype --host dsh --spec design.json --out Prototype.html
python $CLI run --host dsh --label repro --timeout 120 --yes -- python app.py
python $CLI triage debug-logs\repro\combined.log
```

`plan`、`docs`、`prototype`、`scan`、`map` 的输出路径必须在工作区内；绝对路径和 `..` 会被拒绝。

## 工作流模式与安全边界

| `workflowMode` | 行为 | 运行命令 |
|---|---|---|
| `plan`（默认） | 普通运行先写计划、等“执行”；不直接改项目 | `run --yes` |
| `full-authority` | 普通运行不逐条批准；破坏性操作仍需确认 | `run --full-authority` |

- `--yes` 与 `--full-authority` 互斥；旧配置里的 `requireRunConsent=false` **不会**被提升为 full authority。
- 这是插件策略，不改变宿主自己的 Plan / 只读 / 沙箱权限；宿主的限制永远优先。
- 明显破坏性的命令在两种模式下都会被拦截；只有用户明确确认后才用 `--allow-destructive`。
- 记忆、日志、文档、原型里都不应出现 token、密码、私钥、客户数据或完整个人路径。

## 数据位置与隐私

| 数据 | 默认位置 | 是否随应用迁移 |
|---|---|---|
| 插件全局记忆 / 配置 | `<host-home>/programmer-workflow` | 第一阶段插件数据迁移 |
| 工作区记忆 | `<workspace>/.programmer-workflow` | 否，属于项目 |
| 调试日志 | `<workspace>/debug-logs` | 否 |
| 文档 / 原型 | `<workspace>/docs`、`<workspace>/Prototype.html` | 否 |
| DSH 运行数据 | `%USERPROFILE%\.dsh`（可被 `DSH_HOME` 覆盖） | 第二阶段运行数据迁移 |

所有数据默认留在本机；仓库不包含运行时记忆、凭据或日志。`PROGRAMMER_WORKFLOW_GLOBAL` /
`PROGRAMMER_WORKFLOW_HOME` 是显式覆盖，状态页会标记为“外部路径，未由默认迁移覆盖”，需要自行备份。

## 两阶段迁移（可选）

1. **插件数据**：只移动当前宿主的 `programmer-workflow` 目录；预检、备份、SHA-256 校验后再生成脚本。
2. **运行数据**：移动会话、配置、缓存、登录等编辑器数据；必须等第一阶段完成并校验，且适配器同时有
   migrate 与 rollback 脚本。

DSH 设置页和本地设置页都可以准备迁移脚本：第一阶段生成 `run-stage1-plugin.cmd` /
`run-stage1-rollback-plugin.cmd`，脚本使用当前真实 `companion.py` 并显式传入 `--host`；
第二阶段生成 `run-stage2-runtime.cmd` / `run-stage2-rollback.cmd`，向适配器传递
`KIMI_MIG_SRC` / `KIMI_MIG_DEST`（或 DSH 对应变量）。`prepared` 只代表脚本已生成，
只有链接或真实落盘校验通过才显示“已完成”。

Kimi 需要自行配置工具目录；CodeBuddy / Claude / Cursor / Codex 的运行数据迁移尚未适配。
迁移脚本只能在完全退出目标编辑器后运行，`.old` 目录至少保留到稳定使用一天之后。
详情见 [docs/Migration.html](docs/Migration.html)。
重装 DSH 并保留现有数据见 [docs/Reinstall-DSH.md](docs/Reinstall-DSH.md)。

## 常见问题

**设置页没有出现**
DSH：先确认 `dsh-plugin` 已通过 DSH 插件页安装并启用，而不是只复制了目录；再检查 DSH 插件页的
Client 同步错误。DSH 升级后重新安装本地组合包通常能解决协议变化。
Kimi / CodeBuddy：使用 `/programmer-workflow:settings`；若命令没有启动，检查 Agent 是否从**当前
已加载的 Skill** 定位到了 `companion.py`（managed 插件副本也可以），不要依赖固定 home 路径。

**Kimi 本地目录安装报 `EPERM ... symlink`**
安装器会复制本机目录，`.gitignore` 不会阻止测试残留被复制。先删除仓库内 `.tmp-tests` 中失败测试留下的
`pwf-host-*` 目录及其 Junction，再重新添加仓库根目录；不要删除源码、配置或真实记忆。

**本地设置页打不开 / 提示令牌无效**
重新运行 `settings` 命令并用它打印的完整 URL 打开；token 在 URL 的 `#token=` 片段里，
只接受 `X-Programmer-Workflow-Token` 请求头。服务只监听 `127.0.0.1`，不要改成 `0.0.0.0`。

**Kimi 新安装后开关保存又关闭 / config.json 没变化**
设置服务会校验插件、API 协议、宿主、配置根指纹和**完整配置字段 schema 指纹**；固定 `8765` 上是旧版、旧字段集合或其他配置根时不再误复用，
启动器会在随机端口打开正确实例。保存成功后页面显示实际 `configPath` 并做读回校验。
如果当前托管副本本身过旧，先用 `/plugins install` 重新安装当前源码目录并新建会话；只重启应用不会同步源码。
请核对页面路径与你要检查的文件一致；不要删除现有配置或让多个 Kimi 进程共用错误服务。

**`doctor` 说找不到 Python**
安装 Python 3.8+ 并确保 `python` 在 PATH 中；DSH 桌面版自带运行时不能直接当系统 `python` 用。
没有 Python 时仍可使用 Skill 的文本协议，但不要声称命令已执行。

**PowerShell 报 `无法加载文件 ... 因为在此系统上禁止运行脚本`**
使用 `powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 ...`，不要改全局策略。

**命令报 `--host is required`**
指定 `--host dsh|kimi|codebuddy|claude|cursor|codex|generic`，或设置 `PROGRAMMER_WORKFLOW_HOST`。
不存在从当前目录猜宿主、也不存在非 DSH 宿主回退到 `.dsh`。

**迁移按钮是灰的**
第一阶段没有完成/校验，或当前宿主缺少 `companion.py`（可用 `PROGRAMMER_WORKFLOW_CLI` 指定）；
Kimi 还要求 `kimiMigrationTools` 目录同时含迁移与回滚脚本。本地设置页会显示具体原因，
不要只看灰色按钮；`prepared` 不等于 `completed`。

**Kimi / CodeBuddy 会读 DSH 的记忆吗**
不会。每个宿主的数据根独立；DSH 记忆不会被发现、导入或自动同步，手工来源路径也会被拒绝（旧数据保留在原处，不会删除）。宿主隔离前的旧共享根 `~/.workflow-companion` 只能一次性显式导入。确需迁移 DSH 记忆时，在 DSH 内导出并人工审核后，在目标宿主建立独立记忆。

## 仓库结构

```text
skills/programmer-workflow/     全员总则：SKILL.md、通用 references/、共享 scripts/templates/
skills/programmer-leader/       Leader 专家与编排协议
skills/programmer-code-editor/  源码、工程文档、日志分诊、回归与回退
skills/programmer-docs-editor/  Word / Excel / PowerPoint、Anthropic 后端与 A 文件状态机
skills/programmer-prototype-designer/ 原型专家
skills/programmer-reviewer/     只读语义评审
agents/                         leader / executor / complex-executor 绑定
  scripts/lib/config.py         严格校验、合并保存、恢复默认、原子写入
  scripts/lib/settings.py       本地设置页状态与 127.0.0.1 HTTP API
  templates/settings.*          本地设置页 HTML / CSS / JS（无 CDN、无 React）
dsh-plugin/                     DSH Host/Client：设置、余额/用量、迁移 UI、内置迁移工具
commands/                       Kimi / Claude 斜杠命令（含 settings.md）
kimi.plugin.json                Kimi 插件清单
.claude-plugin/                 Claude Code 插件清单
docs/                           安装、迁移、重装指南和生成的架构/功能文档
examples/                       示例计划、原型、演示输出
install.ps1 / install.sh        Windows / macOS-Linux 安装器
tests/                          临时目录测试、契约测试、静态检查
```

## 开发与测试

```powershell
python tests\run_tests.py
node --check dsh-plugin\index.js
node --check dsh-plugin\client.js   # 注意：client.js 是 classic script，详细检查见 tests
node --check skills\programmer-workflow\templates\settings.js
python skills\programmer-workflow\scripts\companion.py settings --help
python skills\programmer-workflow\scripts\companion.py docs --host dsh --spec docs\spec.json --check
```

测试使用临时目录和临时 home，不会写入真实宿主记忆。设置 `WC_NODE` 可以让测试额外检查内联 JS 语法；`WC_SKIP_NODE=1`（或 `WC_NODE=none`）显式跳过 Node 检查。Node 低于 `package.json` 的 `engines` 要求时只打印一次警告；沙箱禁止管道子进程时，真实 spawn 用例会输出明确的 `SKIP:` 原因，其余断言继续执行。
修改 `docs/spec.json` 后重新生成文档，不要手改生成的 HTML：

```powershell
python skills\programmer-workflow\scripts\companion.py docs --host dsh --spec docs\spec.json --out docs
```

Windows 上如果 `pwsh` 不可用，用系统自带的 `powershell`；安装器测试需要 `-ExecutionPolicy Bypass`。

## 版本与发布

- 当前：`v0.2.3` 测试版，**未创建 GitHub Release / Tag**。
- 变更记录：[CHANGELOG.md](CHANGELOG.md)。
- 维护者发布步骤：[docs/GitHub-Publish.md](docs/GitHub-Publish.md)。
- 发布前至少需要：全部测试通过、迁移在真实数据上验证、README 适配矩阵更新、确认没有个人路径/凭据。
- 发现问题请开 GitHub Issue，附上宿主与版本、执行命令、脱敏后的错误日志；不要上传记忆文件或凭据。

## 使用场景征集

我非常希望了解本插件在实际场景中的用法，以帮助确定后续开发方向。如果你愿意分享，欢迎在 [GitHub Discussions](https://github.com/xukirito/programmer-workflow/discussions) 中描述你的使用行业、典型任务和效果反馈，也可以使用[两分钟使用场景模板](https://github.com/xukirito/programmer-workflow/issues/new?template=usage-scenario.md)。

模板只问四件事：行业/领域、使用的主要功能、一个具体例子、可以改进的地方。所有字段都可以跳过。**所有分享均为自愿，不影响你依据 Apache-2.0 使用本项目的任何权利。**

## 社区使用案例

当有人主动分享使用场景时，维护者可以邀请其整理为[社区使用案例](docs/Community-Cases.md)。只有分享者再次确认最终公开内容、署名和脱敏结果后才会展示；可以匿名，也可以要求修改或撤下。希望这种方式让分享者获得可见度，也让后来者看到真实价值，而不是把反馈变成单向索取。

## 开源与商用

本项目根许可证为 [Apache-2.0](LICENSE)。在遵守许可证的前提下，你可以：

- 将本插件用于个人、内部团队或商业项目；
- 修改、复制和分发本项目，也可以分发闭源的衍生作品；
- 将本项目作为更大系统的一部分，不因使用本项目而必须公开你自己的独立代码。

通常需要履行的义务包括：在分发时附上 Apache-2.0 许可证，保留适用的版权和 `NOTICE` 声明，并对修改过的文件给出显著修改说明。Apache-2.0 还包含专利授权及责任限制，但不授予使用项目名称或标识的商标权。移植的 Anthropic 文档组件等第三方内容继续按各自许可证和声明处理。

这是一份便于阅读的摘要，不替代[完整许可证](LICENSE)，也不构成法律意见。商用或生产部署前，请按你的分发方式、第三方组件和组织政策进行审查。

## AI 辅助与使用免责声明

本插件的功能思路、需求方向和部分设计决策由项目作者提出，架构讨论、代码、文档、测试和修改建议等环节使用了 AI 辅助。AI 辅助内容可能存在错误或遗漏，自动化测试和语义评审不能保证适用于所有环境。生产、商用、迁移、权限提升或处理敏感数据前，请独立审查、验证并保留必要备份。

完整披露见 [AI-DISCLAIMER.md](AI-DISCLAIMER.md)。该说明不缩减你在 Apache-2.0 下的权利，也不构成额外使用限制。

## License

[Apache-2.0](LICENSE) © 2026 Workflow Companion Contributors。第三方声明见 [NOTICE](NOTICE) 和 `skills/programmer-docs-editor/NOTICE.md`。
