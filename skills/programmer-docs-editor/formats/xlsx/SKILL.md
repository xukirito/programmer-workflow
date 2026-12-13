---
name: xlsx
description: "电子表格是主要输入或输出时使用。适用于读取、修改或修复 .xlsx、.xlsm、.xltx、.csv、.tsv，新增列、计算公式、格式化、图表、清理数据，从零或从其他数据创建工作簿，以及表格格式转换。交付物必须是电子表格；Word、HTML 报告、独立 Python 脚本、数据库管道或 Google Sheets API 任务不要使用本 Skill。"
license: 完整条款见 LICENSE.txt
---

# XLSX 创建、编辑与分析

| 任务 | 方式 |
|---|---|
| **创建**或**编辑**含公式/格式的工作簿 | `openpyxl`，注意下面的易错点 |
| **批量数据**导入导出 | `pandas`（`read_excel`、`to_excel`） |
| **快速查看**工作表 | `markitdown file.xlsx`，每张表显示为 `## SheetName`；也支持 `.xlsm`，但没有单元格坐标，不能据此规划精确修改 |
| **读取**模型（公式和值） | 分两次 `load_workbook`，见下文 |

> 本地适配：依赖属于可选 Office 运行时，不假定预装。先运行 `office doctor`，不得自动执行 pip/npm 安装；只有用户明确批准后才按准备清单安装。

> 下文脚本路径均相对于本 Skill 目录。

## 每个输出的必要要求

- 除非用户另有要求，全表使用专业字体（Arial、Times New Roman）。
- **公式错误必须为零。** `recalc.py` 报告 `errors_found` 时不得交付，唯一例外是下文的 `not_computed`。认为错误原本就存在时，必须用 `data_only=True` 读取原文件对应单元格证明；新引入的错误与继承的错误看起来完全相同。
- **使用公式，不要硬编码结果。** 应写 `sheet['B10'] = '=SUM(B2:B9)'`，而不是写入 Python 算出的总数；输入变化时工作簿必须能够重算。
- **严格遵循用户规格。** 工作表名、列标题和公式必须完全一致；重新设计后即使更优雅，只要计算内容不同就是失败。
- **在读者可见的位置记录每个假设和硬编码数字**，例如单元格批注或表格末尾旁边的说明。引用真实来源；数字来自用户时明确写“来源：用户”。
- **新建且需要用户填写的工作簿**要有简短图例，标明哪些单元格可编辑，并给一行符合目标格式的真实示例；编辑已有工作簿时不要擅自增加示例行。
- **编辑已有文件时严格匹配原有约定**，其优先级高于本指南。先通过字体颜色、填充或底纹找到指定输入单元格，只写这些位置，保留所有已有公式。

## 重算（文件含公式时必须执行）

openpyxl 写入的是公式字符串，**没有缓存值**。重算之前，读取缓存值的工具（`pandas`、`load_workbook(data_only=True)` 和大多数预览器）看到的公式单元格都是 `None`。

```bash
python scripts/recalc.py output.xlsx [timeout_seconds]   # 默认 30 秒
```

LibreOffice 在**副本**上计算公式，只把结果值写回你的文件，并输出 JSON：`status`（`success` | `errors_found`）、`total_formulas`、`total_errors`、`error_summary`。每类错误最多列出 100 个位置，`locations_truncated` 表示省略数量；应信任 `total_errors`，不要用列表长度判断。修复指出的错误后重新运行。**JSON 含 `error` 而没有 `status` 表示根本没有重算**；只有这种情况退出码非零。`errors_found` 的退出码也是 0，不能把进程正常退出当成工作簿无错误。

**重算通过只证明公式可以求值，不证明公式正确。** 范围差一行或引用错误行仍可能得到无错误的错误数值。建立大网格前先写 2–3 个公式，确认取到预期值。

**即使 `success`，`not_computed` 也会列出 LibreOffice 无法求值的公式**，例如不支持的函数（`_xlfn.XLOOKUP`、`_xlfn.LET`…）或外部工作簿链接（`='[1]Returns Analysis'!$B$2`）。它们保留原值；openpyxl 刚保存过的文件在 Excel 打开前没有值。若需要尽早看到数字，用 `data_only=True` 读取原文件，但保留公式。直接或间接依赖这些公式的正常公式也可能报告 `#NAME?`；不要擅自改动，应告诉用户。用 `IFERROR(B1,0)` 检查此类公式的单元格会得到 LibreOffice 的回退值，保留值可能过期，必须说明。直接编辑工作表 XML 后，要删除每个被改公式的 `<v>`，避免错误公式保留旧缓存值而逃过报告。

## 选择能通过验证的公式

LibreOffice 支持的函数少于 Excel；无法求值的公式在 Excel 打开文件前没有结果值。

- **优先使用 Excel 2007 时代的函数**：`SUMIFS`、`INDEX`、`MATCH`、`IFERROR`、`SUMPRODUCT`，不需要前缀。
- **六个较新的函数可用，但必须加 `_xlfn.` 前缀**：`_xlfn.TEXTJOIN`、`_xlfn.CONCAT`、`_xlfn.IFS`、`_xlfn.SWITCH`、`_xlfn.MAXIFS`、`_xlfn.MINIFS`。openpyxl 会原样写入公式，Excel 在 XML 中也使用带前缀的名称（界面会隐藏前缀）；不写前缀会产生 `#NAME?`。
- **不要使用 `XLOOKUP`、`XMATCH`、`SORT`、`FILTER`、`UNIQUE`、`SEQUENCE`。** 当前运行时的 LibreOffice无法求值；即使某种环境能求值，openpyxl 没有写入溢出元数据，也只会填左上角单元格。查找使用 `INDEX`/`MATCH`，排序、筛选和去重在写单元格前用 Python 完成。
- 缺少 `)` 会报告 `unbalanced brackets`；参数过少（如 `=ROUND(A1)`）不一定报告，LibreOffice 可能仍给值，而 Excel 可能提出修复文件。

## openpyxl 易错点

- **读取模型要加载两次。** `data_only=True` 得到缓存值但看不到公式；默认模式得到公式字符串但没有结果值。一次加载不能同时获得两者。
- **保存 `data_only=True` 工作簿会破坏公式。** 其中已没有公式，保存会把所有公式永久替换成字面量。
- **对 openpyxl 刚写的文件使用 `data_only=True` 会到处得到 `None`**；先运行 `recalc.py`。结果为 `""` 的公式也会读成 `None`。
- **合并单元格只写左上角锚点。** 范围内其他位置是 `MergedCell`，其 `.value` 只读。
- **`.xlsm` 必须给 `load_workbook` 传 `keep_vba=True`**，否则宏会丢失。
- **含空格的工作表名在跨表引用中要加引号**：`='Assumptions Inputs'!$B$5`；不加会得到 `#VALUE!`。
- **保存上传的工作簿可能丢失文本框、形状和切片器。** 先搜索 `xl/drawings/` 中带空格的 `<xdr:sp `，并检查 `xl/slicers/`；存在时告诉用户，或直接编辑工作表 XML。
- **openpyxl 不会修复畸形工作簿**：数字格式中未闭合引号（`'0.00 "USD'`）、以 `=` 开头的定义名称、重复或空白表头都会原样保存，Excel 可能要求修复。
- **局部加粗/斜体的单元格文字会被压平**，除非 `load_workbook(rich_text=True)`；此时 `.value` 是 `CellRichText`，不是 `str`。
- **每个新公式都要单独设置 `number_format`**（日期、百分比、货币）；库不会推断，否则日期显示为 `45337`，30% 显示为 `0.3`。
- **每个新图表都要设置 `chart.roundedCorners = False`，图例和每个自定义标题设置 `.overlay = False`（`chart.legend`、`chart.title`、`chart.x_axis.title`…）；有坐标轴时（饼图/圆环图除外）设置 `chart.x_axis.delete = False` 和 `chart.y_axis.delete = False`**，否则 Excel 可能把标题/图例画到绘图区上、圆化边框或不画坐标轴。
- **使用 `DateAxis` 时设置 `chart.y_axis.crossAx = 500`**，否则 Excel 可能要求修复文件。

## 财务模型

以下约定仅在用户没有另行说明且原文件没有不同约定时使用。

**颜色：** 硬编码输入和场景杠杆用蓝色文字（`0,0,255`）；公式用黑色；跨工作表链接用绿色（`0,128,0`）；跨文件链接用红色（`255,0,0`）；关键假设和用户应填写的单元格用黄色填充（`255,255,0`）。

**数字：** 货币 `$#,##0`，单位写在表头（如 `Revenue ($mm)`）；零显示为 `-`，百分比也一样（`$#,##0;($#,##0);-`）；负数用括号；百分比格式 `0.0%`，**按小数存储**（`0.15` 显示 `15.0%`，存 `15` 会显示 `1500.0%`）；估值倍数 `0.0x`；年份按文本存储（`"2024"`，不要 `2,024`）。

**结构：** 每个假设放在独立且有标签的单元格，公式引用该单元格（`=B5*(1+$B$6)`，不要 `=B5*1.05`）；各预测期间公式保持一致，行中间单独改一个单元格是最常见的静默错误；可能为零的分母必须有保护。

## 依赖

`openpyxl`、`pandas`、`markitdown`（可选 Python Office 运行时）· LibreOffice（`soffice`，通过 `scripts/office/soffice.py`）。使用 `office doctor` 诊断，不得自动安装。
