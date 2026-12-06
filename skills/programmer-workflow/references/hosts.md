# 宿主适配

同一套 Skill 可运行在多个宿主，但每个宿主有独立数据根、配置和记忆，禁止跨宿主回退。

## 数据根与安装位置

| 宿主 | 插件数据根 | Skill/插件入口 |
|---|---|---|
| DSH | `<DSH_HOME>/programmer-workflow`，默认 `~/.dsh/programmer-workflow` | `~/.dsh/skills`、`.dsh/skills`、`.agents/skills`、DSH 根包 |
| Kimi Code | `<KIMI_HOME>/programmer-workflow`，默认 `~/.kimi-code/programmer-workflow` | `~/.kimi-code/skills` 或 `plugins/managed` |
| CodeBuddy | `<CODEBUDDY_HOME>/programmer-workflow` | 用户导入或项目 `.codebuddy/skills` |
| Claude Code | `~/.claude/programmer-workflow` | `~/.claude/skills`、插件 |
| Cursor | `~/.cursor/programmer-workflow` | `~/.cursor/skills`、`.agents/skills` |
| Codex | `~/.codex/programmer-workflow` | `~/.codex/skills`、`.agents/skills` |
| Generic | `~/.programmer-workflow` | `.agents/skills` 与 AGENTS bootstrap |

`--host` / `PROGRAMMER_WORKFLOW_HOST` 显式选择宿主，不根据 cwd 猜测，也不让非 DSH 回退到 `~/.dsh`。每个根包含 `memory/`、`artifacts/`、`logs/` 和 `config.json`。

## 设置入口

| 宿主 | 入口 |
|---|---|
| DSH | 设置 → 程序员工作流（Host/Client Slot） |
| Kimi Code | `/programmer-workflow:settings` 或插件详情 quick link |
| CodeBuddy | 本地设置页 `--host codebuddy` |
| 其他 | CLI/手工配置（若未提供界面） |

本地设置命令：

```bash
python "<skill>/scripts/companion.py" settings --host <host> --workspace . --open
```

`<skill>` 必须来自当前加载的 Skill；managed 安装不能硬编码 `~/.kimi-code/skills`。服务只监听 `127.0.0.1`，token 位于 URL fragment；迁移脚本只准备不执行。设置属于插件功能，不是全员 Agent 工作流。

## 自动加载与记忆触发

- DSH：Skill catalog 和 AGENTS managed block 在任务开始运行 `boot --host dsh`。
- Kimi：`kimi.plugin.json` 的 `sessionStart.skill`、系统提示和 hooks 自动加载。
- CodeBuddy/Claude/Cursor/Codex/Generic：按各自 Skill 发现和 bootstrap 机制加载。
- 没有 bootstrap 或 sessionStart 时，不声称记忆自动注入；记忆读取不是后台定时器。

## 问询工具

| 宿主 | 首选方式 | 完整问卷的回退 |
|---|---|---|
| DSH / Claude / Kimi | 宿主结构化问题工具 | 同一轮编号文本问卷 |
| CodeBuddy / Cursor / Codex / Generic | 宿主选项或提示机制 | 同一轮编号文本问卷 + “其他” |

结构化工具容量不足时不得删减问题或拆成多轮。缺少结构化工具不妨碍任务。

## Python 与环境覆盖

记忆、扫描、运行、分诊和渲染需要 Python 3.8+。没有 Python 时只能手工阅读文本协议，必须明确哪些命令未执行。Windows 路径含空格时加引号。

```text
PROGRAMMER_WORKFLOW_HOST=kimi
PROGRAMMER_WORKFLOW_GLOBAL=/path
PROGRAMMER_WORKFLOW_HOME=/path
PROGRAMMER_WORKFLOW_WORKSPACE=/path
PROGRAMMER_WORKFLOW_CLI=/path/companion.py
```

前两个数据 override 只作用于当前选择的宿主，外部路径需单独备份。`DSH_HOME` 只影响 DSH。
