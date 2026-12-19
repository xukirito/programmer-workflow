# Programmer Workflow 0.2.3 更新说明

- 版本：**0.2.3**
- 分发方式：以中文提交说明推送到 GitHub `main`；不创建 Git tag，不发布 npm 包，不创建 GitHub Release
- 适用宿主：DeepSeek Harness（DSH）、Kimi Code、CodeBuddy、Claude Code、Cursor、Codex、通用项目

## 一、本次修改摘要

1. **配置保存与旧实例识别**
   - 为设置服务增加完整字段集合与版本组成的 `configSchema` 指纹。
   - Kimi hook 复用服务前同时检查宿主、配置根和 schema，避免旧实例缺少新增字段。
   - 插件主页不再指向固定 8765 设置入口；设置统一从当前 Skill 命令或启动器打开。
   - 新增真实 HTTP 保存回归，覆盖 `memoryNudgeEnabled`、`workspaceMaintenanceEnabled`、`workspaceMaintenanceReminderDays`、`feedbackEnabled` 的写入和读回。

2. **Office 文件保护**
   - `office begin` 创建带一致性校验的基线备份，保留原有 A 文件迭代和原子更新。
   - 打包文档的 merge、comment、add-slide 以及自动修复必须显式提供 `--output`，不再隐式覆盖输入。
   - 公开 `add_slide_to_package()` 辅助函数也拒绝缺省输出。
   - 保留任务期间哈希漂移检查、备份后复查、宏部件双向比较和扩展名一致性检查。
   - 明确上游 Office 脚本要求 Python 3.10+，核心命令仍支持 Python 3.8+；准备命令保持 dry-run，不自动安装。

3. **工程质量和 Skill 触发**
   - 所有代码任务始终保留骨架边界、公开契约、依赖方向、状态不变量、资源所有权、最新文件读取和验证要求。
   - 使用封闭 `design_signals` 集合显式标记公开契约、跨模块、数据 schema、共享状态、状态机、并发、资源生命周期、新扩展点和架构变更。
   - triage 与工单通过 `required_references` 强制携带 `maintainability.md`；不再按行数、文件数或 token 预算删除必要设计约束。
   - 局部无信号任务仍不加载完整设计参考，但不减少核心工程底线。

## 二、验证结果

- `python tests/run_tests.py`：**201 项通过，1 项明确跳过**。
- 跳过原因：本机只有 Python 3.8，上游 Office 动态脚本测试要求 Python 3.10+；没有把静态检查或 mock 当作动态执行。
- 独立语义评审：发现的问题已修复，最终 **PASS**。
- `docs/spec.json` 校验通过：29 个模块、45 个功能；HTML 已重新生成并用 Edge 渲染检查。

## 三、升级与现场验证边界

- 本机使用本地插件副本；公司电脑的真实体验来自 GitHub 插件，两个现场不得混用。
- 公司现场需要先安装包含本提交的 GitHub 版本并新建会话，再检查新增开关能否保存到 `config.json`。
- 在该目标现场完成验证之前，配置保存问题应标为**源码修复已验证、目标现场待验收**，不能宣称公司现场已修复。
- 真实 Office 渲染、公式重算和 Python 3.10+ 动态脚本执行仍属于未验证边界。
