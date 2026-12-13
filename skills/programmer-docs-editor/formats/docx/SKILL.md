---
name: docx
description: "创建、读取、修改或分析 Word 文档（.docx）和 Word 模板（.dotx）时使用。适用于目录、标题、页码、信头等专业排版，内容提取与重组、图片插入或替换、文字查找替换、修订和批注，以及报告、备忘录、信函、模板等 Word 交付物。不用于 PDF、电子表格、Google Docs 或与文档生成无关的一般编程任务。"
license: 完整条款见 LICENSE.txt
---

# DOCX 创建、编辑与分析

`.docx` 是由 XML 文件组成的 ZIP 包。按任务选择方式：

| 任务 | 方式 |
|---|---|
| **创建**新文档 | 编写 `docx`（npm）脚本，注意下面的易错点 |
| **编辑**已有文档 | 解包 → 编辑 `word/document.xml` → 重新打包（docx-js 不能打开已有文件） |
| **读取**内容 | `pandoc -t markdown file.docx` |

> 下文脚本路径均相对于本 Skill 目录。

## 使用 docx-js 创建的易错点

本地适配：`docx`（npm）是可选依赖，不假定已经预装。先运行插件的 `office doctor`，不得自动安装。API 本身由模型掌握，但必须避免以下问题：

- **页面默认是 A4。** 需要 US Letter 时设置 `page: { size: { width: 12240, height: 15840 } }`（DXA，1440 = 1″）。
- **横向页面：** 仍传纵向宽高，并设置 `orientation: PageOrientation.LANDSCAPE`；docx-js 会在内部交换宽高。
- **表格需要两处宽度：** 表格设置 `columnWidths`，每个单元格也设置 `width`，两者都用 `WidthType.DXA`（PERCENTAGE 在 Google Docs 中会出问题）。各列宽度之和必须等于表格宽度。
- **表格底纹：** 使用 `ShadingType.CLEAR`，不要用 `SOLID`（会渲染成黑色）。
- **列表：** 不要直接插入字面量 `•`；使用 `numbering` 配置和 `LevelFormat.BULLET`。
- **`ImageRun` 必须提供 `type:`**，例如 `"png"`、`"jpg"`。
- **`PageBreak` 必须位于 `Paragraph` 内。**
- **不要使用 `\n` 换行**；应拆成独立的 `Paragraph` 元素。
- **标题：** 在 `styles.default` 中为实际使用的每一级设置样式（`title`、`heading1`、`heading2`…），例如 `heading1: { run: { font: "Arial", size: 32, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true } }`。每级都要单独设置字体（即使文档已有默认字体）、`before`、`after`（即使为 0）和 `keepNext`；内建样式不会自动补齐这些值。
- **目录：** 标题必须使用内建 `HeadingLevel.*`；自定义标题样式必须设置 `outlineLevel`，否则不会进入目录。
- **不要用表格模拟水平线**；应使用段落底边框。
- **点线引导符或同一行右对齐：** 在 `TextRun` 内使用 `PositionalTab`（`alignment: PositionalTabAlignment.RIGHT`、`leader: PositionalTabLeader.DOT`），不要用字面量句点或空格填充。

## 验证输出

生成 `.docx` 后要渲染并实际查看：

```bash
# 删除 ZIP 的目录项；云协同打开时，Word 可能拒绝含这些项的文件
zip -d output.docx '*/' >/dev/null || true
python scripts/office/soffice.py --headless --convert-to pdf output.docx
pdftoppm -jpeg -r 100 output.pdf page
# 然后用图片读取工具查看这些 JPG
ls page-*.jpg
```

`pdftoppm` 会按总页数补零，例如 `page-01.jpg`…`page-12.jpg`。

## 编辑已有文档

旧 `.doc` 必须先转换：`python scripts/office/soffice.py --headless --convert-to docx file.doc`。

```bash
# 不用 unzip，因为它会恢复符号链接；外部 DOCX 一律按不可信输入处理
python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall('unpacked')" doc.docx
# 合并被拆碎的 run，使可见文字可以被查找
python scripts/merge_runs.py unpacked/
# 原地编辑 unpacked/word/document.xml；禁止重新格式化或美化 XML
(cd unpacked && rm -f ../out.docx && zip -XrDy ../out.docx .)
# XSD 检查；--auto-repair 可修复常见问题
python scripts/office/validate.py out.docx --original doc.docx
# 修订模式：用 --author "<修订者名称>" 检查每处编辑是否都有修订记录
```

Word 会因为修订 ID、拼写检查标记等把文字拆到许多 `<w:r>` run 中，因此界面上连续的一句话在 XML 里未必连续。`merge_runs.py` 合并在 `word/document.xml` 中相邻且格式一致的 run，不改变内容或渲染；也可直接处理 `.docx`：`python scripts/merge_runs.py doc.docx -o merged.docx`。

**修订：** 修订模式使用 `--author "<修订者名称>"` 验证（还需 `--original`）。它会报告没有包在 `<w:ins>`/`<w:del>` 中的文字改动；这类遗漏很容易发生，而且在接受修订后的视图里不可见。run 必须包在带 `w:id`、`w:author`、`w:date` 属性的 `<w:ins>`/`<w:del>` 中。`<w:del>` 内文字元素是 `<w:delText>`，不是 `<w:t>`。删除段落标记（`<w:pPr><w:rPr><w:del w:id=".." w:author=".." w:date=".."/></w:rPr></w:pPr>`）表示“把本段并入下一段”，所以删除整个段落时还要给每个 run 加上 `<w:del>`。`<w:del/>` 必须位于 rPr 的其他子元素之前，顺序由 schema 约束。

生成接受全部修订的干净副本：`python scripts/accept_changes.py in.docx out.docx`。

接受被删除的段落标记时，应把该段与下一段连接；如果段内 run 全被删除，该段才消失。Word 会这样处理，但 `accept_changes.py` 和 `pandoc --track-changes=accept` 并非总能做到。二者都可能只删掉文字而留下空段，在自动编号时表现为多余的空项目符号：

- `pandoc --track-changes=accept` 不会连接段落。
- `accept_changes.py`（LibreOffice）通常能正确连接，但被删段落后紧跟空白间隔段时除外。

任一视图中由上述原因产生的空项目符号是视图产物，不是文档缺陷；应在 XML 中检查段落删除。

## 批注

批注需要六个互相关联的文件。使用辅助脚本：若还要编辑 `document.xml`，优先用目录模式，省去一次解包/打包；否则直接处理 `.docx`：

```bash
# 对已经解包的目录添加批注；同时放置锚点标记时推荐
python scripts/comment.py unpacked/ "费用和开支上限过低"
python scripts/comment.py unpacked/ "同意" --parent 0

# 直接对 .docx 添加批注
python scripts/comment.py contract.docx "这个上限过低" -o annotated.docx
```

脚本会写入 `comments.xml`、`commentsExtended.xml`、`commentsIds.xml`、`commentsExtensible.xml`、关系文件和内容类型覆盖。批注 ID 自动分配。随后脚本会输出需要加入 `word/document.xml` 的 `<w:commentRangeStart>`/`<w:commentRangeEnd>`/`<w:commentReference>` 片段；只有放好这些锚点标记，批注才会锚定到具体文字并显示。

## 依赖

`docx`（可选 npm Office 运行时）· `pandoc` · LibreOffice（`soffice`）· `pdftoppm`（Poppler）。使用 `office doctor` 诊断，不得自动安装。
