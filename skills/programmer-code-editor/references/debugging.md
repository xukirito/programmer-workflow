# 代码调试 · 插桩、运行、分诊与清理

闭环：提出假设 → 按工作流模式获批 → 最小插桩 → 最小复现 → 分诊 → 修复 → 回归 → 移除日志。调试是代码专家的职责，不转给其他角色。

## 触发与选择

适合：同一 bug 多次修复失败、只在某机器/偶发、测试无法复现、堆栈缺失或噪声过大。

可选方向：

1. 最小日志 + 自动运行 + 分诊（推荐）；
2. 只加日志，由用户运行；
3. 静态分析、二分或最小复现；
4. 需要实机/硬件清单。

`workflowMode=plan` 先获批准后使用 `run --yes`；`full-authority` 普通调试命令使用 `--full-authority`。宿主只读/沙箱始终优先。

若 active 工作区环境事实同时声明纯开发/无硬件、配置 `devOnlyAutoInstrument=true` 且 boot 为 `devOnlyDirect=true`，可直接加最小可逆日志，不再询问“能否加日志”；运行命令仍按工作流模式审批。条件缺失时不得声称该捷径。

## 插桩合同

```text
[DBG-<ticket>-<n>] <iso time> <function/phase> key=value key=value
```

记录函数入口/出口、输入形状与标识、分支条件、状态迁移、外部调用状态/延迟、捕获异常、并发 request/task id。

- 一行一个事件；秘密和 PII 脱敏，字符串约 200 字符截断。
- 循环采样，不逐行刷屏；稳定前缀便于 triage。
- 使用单补丁或 `DEBUG` 开关，确保能完整移除。

## 语言示例

Python：

```python
import logging, os
log = logging.getLogger("dbg")
if os.environ.get("DEBUG"):
    logging.basicConfig(level=logging.DEBUG, format="%(asctime)s %(levelname)s %(message)s")
log.debug("[DBG-auth-1] enter user_id=%s token_present=%s", user_id, bool(token))
```

JavaScript/TypeScript：

```js
const dbg = (...args) => process.env.DEBUG && console.error("[DBG-auth-1]", ...args)
dbg({ userId, hasToken: Boolean(token), route: req.path })
```

C/C++：

```c
fprintf(stderr, "[DBG-render-1] frame=%llu index=%zu ptr=%p\n",
        (unsigned long long)frame, index, (void*)ptr);
```

C#、Java、Go、Rust 同样使用既有 logger/stderr 和 request/correlation id；内存问题优先 ASan/UBSan/Valgrind，Go 使用 `go test -race`，Rust 使用 `RUST_BACKTRACE=1`。浏览器使用带前缀的 `console.debug` 与 Network 面板，不记录 token 或完整请求体。

## 运行与分诊

```bash
python "<skill>/scripts/companion.py" run --host <host> --label login-repro --timeout 120 --yes -- python -m app --case login
# full-authority 时将 --yes 换成 --full-authority
```

runner 检查明显破坏命令，捕获 stdout/stderr 到 `debug-logs/<timestamp>-<label>/combined.log`，写入 meta、超时终止进程树并返回有界尾部。

```bash
python "<skill>/scripts/companion.py" triage "debug-logs/<dir>/combined.log" --host <host>
```

生成 `TRIAGE.md` 与 `TRIAGE.json`：错误签名、首个上下文、异常堆栈、DBG 频率、候选假设和验证顺序。假设不是结论；一次只加一个探针并重跑比较，不同时改变多个变量。

## 硬件协作

依赖设备、总线、固件或物理环境时：

1. 明确本机无法验证的部分。
2. 列出设备型号/版本、固件、宿主 OS、连接/端口/驱动/权限、复现步骤和时序。
3. 记录预期与实际指示灯/日志/响应，以及需要回传的串口日志、dmesg、厂商工具、截图或波形。
4. 给安全复位步骤，由用户执行并回传；不得声称已接触设备。

纯开发/无硬件工作区不因此阻塞，但要注明哪些结论仍未实机验证。

## 清理与回退

1. 移除临时日志或保留在 `DEBUG` 开关后。
2. 添加针对性回归并运行相关测试。
3. 报告根因、证据、实际修改文件和剩余不确定性。
4. 回退只针对本工单改动，保留其他执行 Agent 的有效修改。
5. 不在热路径遗留高量日志，不在日志中保存秘密，不把生产部署/迁移当调试命令。
