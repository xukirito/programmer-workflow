# 发布到 npm，让 DSH 图形界面按名称安装

DSH 的 **插件 → 添加插件** 对话框把裸包名交给 pnpm。裸名 `dsh-plugin-programmer-workflow`
只有在 npm registry（或当前选择的镜像）上存在时才能解析；GitHub 仓库本身不会让这个裸名生效。
因此“输入包名 → 安装”需要先把根目录包发布到 npm。

## 一次性准备

```powershell
npm login
npm whoami
```

`npm whoami` 必须返回你的 npm 用户名。然后在仓库根目录执行：

```powershell
npm test
npm publish --access public
```

`prepublishOnly` 会再跑一次测试；`files` 白名单会排除 `.tmp-tests`、`__pycache__` 和测试目录。
发布成功后检查：

```powershell
npm view dsh-plugin-programmer-workflow version
```

## 在 DSH 图形界面安装

1. 打开 DSH → 左侧 **插件** → **添加插件**。
2. 在包名输入框填写：
   ```text
   dsh-plugin-programmer-workflow
   ```
3. 选择 Registry（默认 npm，国内可切到 npmmirror；镜像同步可能延迟）。
4. 点击 **安装**，等待 pnpm 完成；按提示重启/刷新。
5. 打开 **设置 → 程序员工作流**，确认 Host/Client 已加载。

## 版本更新

修改代码后先改 `package.json`、`VERSION`、`kimi.plugin.json` 的版本号，再：

```powershell
npm test
npm publish --access public
```

DSH 插件页的 **Versions** 区域会显示可更新版本；也可以卸载后重新按名称安装。

## 如果暂时不发布

仍可使用：

```powershell
dsh plugin --profile web add github:xukirito/programmer-workflow
```

或在 **添加插件** 中填写本地绝对路径 / GitHub 地址 / tarball。裸包名在发布前会得到 404，这是
DSH 的 registry 解析行为，不是插件清单错误。

## 命名

当前根包名是 `dsh-plugin-programmer-workflow`。`dsh-programmer-workflow` 不是同一个 npm 包；
如果希望使用更短的名字，需要把根 `package.json` 的 `name` 改成它并重新发布，或者在 npm 上发布一个
单独的别名包（不推荐，两个包同时声明 `programmer-workflow` loader entry 会冲突）。
