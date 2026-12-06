# Programmer Workflow 0.2.1 更新说明

- 版本：**0.2.1**
- 状态：源码已推送到 GitHub；**未创建 Git tag，未发布 npm 包，也未创建 GitHub Release**
- 适用宿主：DeepSeek Harness（DSH）、Kimi Code、CodeBuddy、Claude Code、Cursor、Codex、通用项目
- 中文说明对应源码目录中的 `VERSION`、`package.json`、`dsh-plugin/package.json`、`kimi.plugin.json`、`.claude-plugin/*` 与 CLI/Host 常量

## 一、本次更新概览

0.2.1 是一次职责拆分与体验修复版本：把通用规则、角色专家和插件功能彻底分开，补齐记忆生命周期、
Kimi 设置持久化和 DSH 真实用量统计。核心变化：

1. **Skill 职责拆分**：`programmer-workflow` 只保留全员通用总则；新增 `programmer-leader`、
   `programmer-prototype-designer`、`programmer-reviewer` 三个角色 Skill，编排、调试、文档、原型
   参考移入各自属主角色。
2. **三类 Agent 编排**：模型路由收敛为 `lead / routine / complex` 三类，code/docs/prototype/reviewer
   变成按工单加载的专业化 Skill；旧五角色配置自动、确定性地迁移，保留模型与 Skill 偏好。
3. **记忆完整生命周期**：新增确定性 `memory recall`；候选捕获、审批、审核归档都有显式触发规则，
   推断习惯永不自动生效，也不按时间自动删除。
4. **Kimi 设置持久化修复**：设置服务发布非敏感的身份指纹；过期或配置根不匹配的固定端口服务不再
   被误复用或误杀；保存成功后读回校验并显示实际 `configPath`。
5. **DSH 余额与真实用量**：新增 `usage.js` 增量统计本机会话 token；左下角两行卡片显示官方余额与
   今日/近 7 日用量，悬停查看摘要，独立按钮刷新，跳转官方完整用量页。
6. **完整问询与卡住升级**：结构化问询不再设每轮问题数上限，容量不足时降级为同一轮完整文本问卷；
   重复“方向错了/不是我要的”计入失败尝试，达到阈值后停止同方向试错。

## 二、Skill 职责拆分

- `skills/programmer-workflow/SKILL.md` 现在只包含所有 Agent 通用的规则：记忆、问询、卡住升级、
  环境预检、工作流权限、长输入提示与项目上下文；不再包含领导调度、专业实现或插件功能教程。
- 新增角色 Skill：
  - `programmer-leader`：需求汇总、验收定义、工单拆分与分派、模型路由选择、一次最终评审组织；
  - `programmer-prototype-designer`：UI/UX/视觉/美术/模型概念的离线可评审原型；
  - `programmer-reviewer`：只读语义评审，不修改实现。
- 参考文档随属主迁移：编排协议入 leader，日志插桩/分诊/回退入 code-editor，Architecture/Features
  入 docs-editor，原型规范入 prototype-designer。
- 截图、迁移、设置、余额仍是**插件功能**，不进入通用 Agent 规则。
- 角色文档以中文为主，标识符与协议标记保持可执行。
- `install.ps1` / `install.sh` 同步安装全部 5 个专家 Skill；`agents/` 目录改为
  `leader / executor / complex-executor` 三个绑定（不含模型 frontmatter）。

## 三、三类 Agent 编排

- 模型路由只有 `lead`（宿主主模型偏好）、`routine`（普通执行）、`complex`（复杂执行与升级）三类；
  工单用 `specialization`（code/docs/prototype/reviewer）+ `execution_class`（routine/complex）描述。
- 普通与复杂执行可以并行，同文件仍按队列串行取锁，后写者基于最新哈希继续。
- 旧五角色配置（code/docs/reviewer/escalation 等）在加载时确定性迁移到三类路由，模型与专家 Skill
  偏好保留；配置校验新增 `agentOrchestrationSkills` 专家映射的严格检查。
- 设置页三个路由输入框新增各宿主示例与“何时留空 Lead、何时给 complex 配更强模型”的说明，并链接到
  新的模型名称指引页（`model-guide.html`）：映射 Kimi 显示名到合法 alias，给出 DSH
  provider/model/effort 示例，不编造未验证的别名。
- 代码专家新增可维护性规则：确定性单向变换可借用函数式组合；底层内存/存储路径保持显式所有权与
  简单指针/资源调用；绝不为满足范式而重写已有可读代码。

## 四、记忆与问询

- `memory recall --query ... --file ...`：无模型调用的确定性相关记忆召回，只返回 active 条目；
  无匹配时明确提示“不会用 proposed 或推断补位”。
- 候选捕获、审批、审核归档各有显式触发点（明确记住、持久决策、重复证据、交接前）；合并归档必须
  人工审核，不按时间自动归档或删除。
- 问询协议：一次问全、一轮一决策；结构化工具容量不足时使用同一轮文本问卷，不再截断问题。
- 卡住语义：重复“修改不对/方向错了/不是这个意思”计入实质失败尝试；用户明确要求停止时立即停止；
  达到阈值后给出行业做法/加日志定位/重述需求/缩小范围四个方向。

## 五、Kimi 设置持久化

- 回环设置服务在健康接口中发布非敏感的协议版本、宿主与配置根指纹；固定 `8765` 端口上是旧版或
  其他配置根的服务不再被误复用，也不会被误杀。
- 启动器自动发现或启动正确的随机端口实例；保存成功后读回校验并显示实际 `configPath`，失败时保留
  草稿；分区导航在刷新后保留 URL token。

## 六、DSH 余额与真实用量

- 左下角账号栏上方改为两行卡片：官方余额 + 今日/近 7 日 tokens；悬停/聚焦显示钱包与请求数摘要；
  主卡跳转官方完整用量页，独立按钮刷新；含轨道、加载、错误状态，并自带样式与主题变量作用域。
- 新增 `usage.js`：增量折叠本机会话的 `assistant/message.usage`，跳过继承事件，冷扫描期间让出主
  线程，报告部分失败；**缓存只有计数**，不保存提示词/响应正文、凭据，也不做硬编码费用估算。
- 功能关闭时不发起请求、不扫描会话。

## 七、验证结果

| 场景 | 结果 |
|---|---|
| `python tests/run_tests.py`（本机，自动探测 Node） | **167 tests, OK** |
| 插件清单 JSON（kimi/claude/marketplace/dsh/根 package） | 全部可解析，版本统一 0.2.1 |
| 6 个 SKILL.md frontmatter description | 均 ≤500 字符（DSH 目录上限） |
| 生成页面 `docs/Architecture.html` / `docs/Features.html` | 由 `docs/spec.json` 重新渲染，版本 0.2.1 |

安全性/完整性检查：提交前已扫描改动文件，未发现 token、私钥、密码或真实账号凭据；
`.tmp-tests/`、`.programmer-workflow/`、`__pycache__`、`.vs/` 等临时产物未纳入提交。

## 八、已知限制

- **真实宿主加载未逐一验证**：新增的三个角色 Skill 与 agents 绑定在各宿主加载器中的实际发现与
  调用仍需人工确认；manifest 静态检查通过不等于加载器验证通过。
- **真实迁移/回滚未执行**：仍为临时目录与契约测试；真实用户数据迁移前请先备份。
- 本版本未创建 Git tag、未 npm publish、未创建 GitHub Release；发布策略由维护者决定。

## 九、升级与安装注意

1. 安装/升级前先备份现有宿主数据目录。
2. 旧五角色编排配置会在首次加载时自动迁移到三类路由；如需核对，保存一次设置后重新运行
   `companion.py boot --host <dsh|kimi> --workspace . --json`。
3. DSH 使用根包安装或 `dsh plugin --profile web add github:xukirito/programmer-workflow`；
   Kimi 使用 `/plugins install`，升级后开新会话确认实际加载副本版本为 0.2.1。
4. Kimi 设置页若曾停留在固定 8765 端口的旧服务，本版本会自动识别并改用正确实例；请核对页面
   显示的 `configPath` 与你要检查的文件一致。
