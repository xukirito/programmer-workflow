# Architecture 与 Features 文档

触发语包括“总结工程架构/功能、画架构图、接手这个项目、summarize architecture/features”。输出固定为两个离线交互文件：

- `docs/Architecture.html`
- `docs/Features.html`

## 流程

1. 仅在仓库很大或范围不清时确认范围，默认整个工作区。
2. 收集证据：

   ```bash
   python "<skill>/scripts/companion.py" map --host <host> --workspace . --out .programmer-workflow/project-map.json
   ```

   继续读 manifests、入口、路由、schema、测试、CI 和关键模块，不能只凭目录名推断。
3. 在 `docs/spec.json` 写入同时含 `architecture` 和 `features` 的 spec。
4. 校验并渲染：

   ```bash
   python "<skill>/scripts/companion.py" docs --host <host> --spec docs/spec.json --check
   python "<skill>/scripts/companion.py" docs --host <host> --spec docs/spec.json --out docs
   ```

5. 告知用户用浏览器打开两个 HTML，可搜索、筛选、查看依赖图，底部提交评审并导出 JSON。
6. 收到反馈或 `*.review.json` 后修改 spec 并重渲染；spec hash 改变时说明旧评审链接已失效。

不得手改生成 HTML；renderer 负责 schema、清理和评审 UI。

## 证据规则

- 每个模块/功能至少一个 `evidence` 路径或用户陈述；缺少时设 `confidence: low` 并加入 `questions`。
- 区分 observed（文件/路由/测试证实）、inferred（命名或结构推断）、unknown（无证据）。
- 不为填满页面编造端点、模块或功能；空章节比虚构好。
- 行数由 renderer 从真实文件填充，不猜测。
- 使用仓库相对 POSIX 路径，不写绝对路径。

## 核心结构

```json
{
  "architecture": {
    "project": {
      "name": "My App",
      "tagline": "一句话定位",
      "summary": "2–4 段：问题、用户和边界。",
      "version": "1.2.0",
      "commit": "abc1234",
      "generated_at": "",
      "language": "zh-CN",
      "confidence": "high",
      "scope": ["src", "docs"],
      "source": "源码 + 运行验证"
    },
    "stack": [{"name": "Python", "version": "3.12", "role": "后端", "evidence": "pyproject.toml"}],
    "layers": [{"id": "api", "name": "接口层", "description": "HTTP 入口与校验"}],
    "modules": [
      {
        "id": "auth",
        "name": "认证",
        "layer": "api",
        "path": "src/auth",
        "role": "登录、会话与权限校验。",
        "responsibilities": ["签发 token", "校验权限"],
        "key_files": [{"path": "src/auth/service.ts", "purpose": "核心逻辑"}],
        "depends_on": ["db"],
        "used_by": ["api"],
        "evidence": ["src/auth/service.ts", "tests/auth.test.ts"],
        "confidence": "high"
      }
    ],
    "flows": [
      {
        "id": "login",
        "name": "登录",
        "summary": "从请求到会话建立。",
        "steps": [{"actor": "Client", "action": "POST /login", "target": "api", "detail": "提交凭据", "evidence": "src/routes.ts"}],
        "artifacts": ["session cookie"],
        "failure_modes": ["密码错误", "账号锁定"]
      }
    ],
    "decisions": [],
    "risks": [],
    "questions": [],
    "file_index": [{"path": "src/auth/service.ts", "module": "auth", "purpose": "核心逻辑", "lines": 0}],
    "glossary": []
  },
  "features": {
    "project": {"name": "My App", "summary": "...", "language": "zh-CN", "confidence": "high"},
    "domains": [{"id": "account", "name": "账号", "description": "注册、登录、权限"}],
    "features": [
      {
        "id": "f-login",
        "name": "登录",
        "domain": "account",
        "status": "implemented",
        "priority": "P0",
        "summary": "邮箱密码登录并建立会话。",
        "user_value": "进入产品。",
        "entry_points": ["POST /login", "src/routes.ts"],
        "user_flow": ["输入邮箱密码", "提交", "设置会话", "跳转首页"],
        "inputs": ["email", "password"],
        "outputs": ["session cookie"],
        "dependencies": [],
        "tests": ["tests/auth.test.ts"],
        "evidence": ["src/auth/service.ts"],
        "confidence": "high"
      }
    ],
    "journeys": [],
    "questions": [],
    "glossary": []
  }
}
```

字段规则：

- `status`：`implemented`（已工作且有验证）、`partial`（主路径可用但有缺口）、`planned`（仅计划）。
- `priority`：P0–P3；`confidence`：high/medium/low；`severity`：high/medium/low。
- ID 稳定、短，使用 `[A-Za-z0-9_.:-]`；依赖只能引用存在的 ID，悬空引用会被清理。
- 大仓库按 scope 拆分，不把几百个文件塞入一页。

## 页面与评审契约

Architecture 包含模块筛选、依赖图、真实流程、决策、风险、待确认和文件索引；Features 包含领域覆盖、状态筛选、功能矩阵、用户旅程和功能详情。两页都有评审栏、通过/请求修改、导出 JSON 和复制摘要。

- localStorage key：`wc-review:<kind>:<spec_hash>`。
- 导出：`programmer-workflow-<kind>-review-<timestamp>.json`。
- 用户把评审 JSON 放入仓库时，读取并处理意见，不忽略阻断项。

## 完成检查

- 两个 HTML 都能离线打开，无外部字体/CDN。
- 每个模块/功能都有真实证据，至少一个端到端流程。
- 摘要区分 observed 与 inferred，风险/问题具体。
- 用户已得到打开和评审方式。
