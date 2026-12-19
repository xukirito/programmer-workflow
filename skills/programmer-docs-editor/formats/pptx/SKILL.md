---
name: pptx
description: "只要输入或输出涉及 .pptx/.potx 就使用，包括创建演示文稿、路演稿和幻灯片，读取或提取文字，编辑、合并、拆分演示文稿，以及处理模板、版式、演讲者备注和批注。用户提到 deck、slides、presentation 或相关文件名时触发，不论提取内容后续用于何处。"
license: 完整条款见 LICENSE.txt
---

# PPTX 创建、编辑与分析

`.pptx` 是由 XML 文件组成的 ZIP 包。按任务选择方式：

| 任务 | 方式 |
|---|---|
| **创建**新演示文稿 | 编写 `pptxgenjs` 脚本；除用户明确要一次性草稿外，按[结构化演示文稿](#结构化演示文稿)构建 |
| **编辑**已有演示文稿或基于模板构建 | 解包 → 编辑 `ppt/slides/slideN.xml` → 重新打包 |
| **读取**内容 | `python scripts/slide_text.py deck.pptx`（每页在 `<!-- Slide number: N -->` 标记下输出一块）；视觉网格用 `python scripts/thumbnail.py deck.pptx` |

## 脚本

路径均相对于本 Skill 目录，其余只使用 Python、`node` 或 shell。

| 脚本 | 用途 |
|---|---|
| `scripts/slide_text.py deck.pptx` | 以 Markdown 输出每页标题、文字、表格、图表数据（散点/气泡图只给系列名）、图片替代文字和演讲者备注；也读取 `.potx` |
| `scripts/thumbnail.py deck.pptx [prefix]` | 生成带页码的幻灯片网格，便于选择模板版式；只支持 `.pptx`。务必传 `prefix`，默认 `thumbnails` 会覆盖同目录其他演示文稿的网格 |
| `scripts/add_slide.py unpacked/ slide2.xml [--after slideN.xml]` | 复制幻灯片或 `slideLayoutN.xml`，并处理全部包注册；也可用 `-o out.pptx` 直接处理 `.pptx` |
| `scripts/clean.py unpacked/` | 删除不再被引用的幻灯片、媒体和关系；必须在 `<p:sldIdLst>` 最终确定**之后**运行 |
| `scripts/apply_theme.js` | Node 模块：`const { applyTheme } = require("<本 Skill 目录>/scripts/apply_theme.js")`；在 `pres.writeFile()` 后执行 `await applyTheme("deck.pptx", THEME)`，把主题颜色和名称（XML 转义）写入主题。也可运行 `node scripts/apply_theme.js deck.pptx theme.json` |
| `scripts/office/validate.py deck.pptx [--original src.pptx]` | 检查 schema、关系、内容类型、图表和幻灯片，并给出修复位置；模板派生文件必须传 `--original`，以模板为基线，避免把模板已有 XSD 错误当成新增问题 |
| `scripts/office/soffice.py --headless --convert-to pdf deck.pptx` | LibreOffice 包装器；在此沙箱直接运行裸 `soffice` 可能挂起 |

## 使用 pptxgenjs 创建的易错点

本地适配：`pptxgenjs` 是可选依赖，不假定预装。先运行 `office doctor`，不得自动安装。API 本身由模型掌握，但必须避免以下问题：

- **添加幻灯片前设置 `pres.layout`。** 默认 `LAYOUT_16x9` 画布是 **10" × 5.625"**，不是 13.3" 宽。越界坐标不会被截断，形状只会落在幻灯片之外。`LAYOUT_WIDE` 是 13.3" × 7.5"。
- **十六进制颜色不带 `#`，也不能是 8 位。** 应写 `color: "FF0000"`；`"#FF0000"` 和把 alpha 写进颜色（`"00000020"`）都会**损坏文件**。透明度分别用填充/图片的 `transparency: 0-100` 和阴影的 `opacity: 0.0-1.0`，混用会被静默忽略。
- **pptxgenjs 会原地修改选项对象**（首次使用时把值转换为 EMU）。两个 `add*` 调用不能共享同一个 `shadow`/options 对象，每次都要新建。
- **阴影 `offset` 必须 ≥ 0**，负值会损坏文件。向上投影使用 `angle: 270` 和正偏移。
- **`letterSpacing` 会被静默忽略**；真正的选项是 `charSpacing`。
- **列表：** 每项设置 `bullet: true`，不要直接写 `•`（会出现双重项目符号）。除最后一项外，每个数组项设置 `breakLine: true`。项目符号段落间距用 `paraSpaceAfter`，不要用 `lineSpacing`（会产生巨大间隙）。
- **每个输出文件使用一个新的 `new pptxgen()`**，不能复用实例。
- **`rectRadius` 只对 `ROUNDED_RECTANGLE` 有效**，对 `RECTANGLE` 无效。
- **不支持渐变填充**；用渐变图片作背景。
- **没有 `placeholder` 的每次 `addText` 都要 `isTextBox: true`**，否则形状缺少 `txBox="1"`，屏幕阅读器会把文字当成“图形”而不是文本框。视觉不变但可访问性受损。
- **文本框有内建内边距**；文字需要与形状、线或图标保持相同 x 坐标时设 `margin: 0`。
- **演讲者备注用 `slide.addNotes("...")`**（每页一次纯文本），不要放进页面文本框。
- **图表保持原生。** PowerPoint 支持的图表都用 `addChart()`（组合图传 `{type, data, options}` 数组）。库未暴露的原生功能（趋势线、误差线）通过额外系列计算或后处理 OOXML 实现，不要退化为渲染图片。只有 PowerPoint 没有原生形式的图表（桑基图、网络图、和弦图）才用图片。
- **默认图表没有标题、数据标签且配色过时。** 设置 `showTitle` + `title`、`showValue: true` + `dataLabelPosition`、`chartColors: [...]`，并简化边框（`catAxisLabelColor`/`valAxisLabelColor`、`valGridLine: { color, size }`、`catGridLine: { style: "none" }`，单系列时 `showLegend: false`）。
- **堆积条形图/柱形图的 `dataLabelPosition` 只能是 `ctr`、`inEnd` 或 `inBase`**；`outEnd` 会**损坏文件**。
- **组合系列使用 `secondaryValAxis`/`secondaryCatAxis` 时，图表选项必须同时提供 `valAxes` 和 `catAxes`，各两个条目。** 否则 pptxgenjs 会写出未声明的坐标轴 ID，PowerPoint **丢弃图表**并报告文件损坏；只给 `valAxes` 不够。
- **`writeFile()` 后运行 `python scripts/office/validate.py deck.pptx`。** 它能发现多种 PowerPoint 拒绝或修复的图表/幻灯片 XML 问题，包括上面两项。应在生成器中修复并重建，不要手改打包后的 XML。
- **不要重排 `<p:presentation>` 的子元素。** pptxgenjs 把 `<p:notesMasterIdLst>` 紧跟在 `<p:sldIdLst>` 后，并让两个 master 指向同一主题部件；移动元素可能导致同一文件无法打开。
- **图标：** 用 `react-icons` 渲染 SVG（`ReactDOMServer.renderToStaticMarkup`），用 `sharp` 以至少 256px 栅格化，再通过 `addImage({ data: "image/png;base64," + buf.toString("base64") })` 插入，必须保留 `image/png;base64,` 前缀。`react-icons`、`react`、`react-dom`、`sharp` 都是可选 Office 运行时包，由 `office doctor` 诊断，不得自动安装。
- **`defineSlideMaster()` 创建的是幻灯片“版式”，不是母版**；每次调用生成一个 `slideLayoutN.xml`，都位于同一个不可更改的母版下。对用户也称“版式”。
- **`pres.company` 和 `defineSlideMaster()` 的 `title` 写入 XML 时不会转义**。其中含 `&`（如 `"Harrow & Sons"`）会使 `docProps/app.xml` 或版式无法解析，`validate.py` 失败。这些位置及匹配的 `masterName` 要写 `&amp;`。`title`、`subject`、`author`、章节标题、`objectName`、备注和幻灯片文字会自动转义。

### 结构化演示文稿

基于主题、版式、占位符和章节构建的演示文稿可以集中调整风格，也便于在 PowerPoint 中继续编辑。除非用户明确要一次性草稿，所有新演示文稿都按此方式构建。

1. **主题优先：** `const THEME = { name, headFontFace, bodyFontFace, colors: { dk1, lt1, dk2, lt2, accent1 … accent6, hlink, folHlink } }`，颜色用十六进制。`pres.theme` 只接收两个字体；之后不要再命名字体，标题用标题字体，其他文字用正文字体。图表文字例外，它硬编码 Arial，应把相应 `*FontFace` 设为 `"+mn-lt"`（主题正文；`"+mj-lt"` 是标题字体）。
2. **所有颜色都通过 `const C = pres.SchemeColor` 引用**：`C.text1`/`C.text2` 对应 `dk1`/`dk2`，`C.background1`/`C.background2` 对应 `lt1`/`lt2`。只接受十六进制的选项从 `THEME` 读取：`valGridLine.color`、`catGridLine.color`、`shadow.color`，以及单系列条形图的 `invertedColors` 或多系列 `chartColors`。在 scheme 位置直接写十六进制会生成 `<a:srgbClr val="bg2"/>`，而且不会随后续主题变化。
3. **章节：** 在章节第一页之前 `pres.addSection({ title })`，之后每次 `addSlide` 都传 `sectionTitle`。未设置章节的页面，以及预先声明全部章节后表格自动分页产生的续页，会落入多余的“Default-N”章节。
4. **每种页面框架一个版式**（`defineSlideMaster()`）：标题页、章节分隔页、仅标题页、图表+评论页、表格页；明暗设计交替时分别建立变体。文本区域使用命名占位符，包含位置、尺寸、字重和 `color`；图表、图片和表格占位符也要 `color`，否则提示文字和 run 数组会硬编码成 `000000`。页脚、Logo 和 `slideNumber` 放在版式上，不要逐页放置。
5. **按名称填充：** `addSlide({ masterName, sectionTitle })`，然后 `addText("…", { placeholder: "title" })`，不传位置、尺寸或颜色；占位符未设置的属性（斜体、`align`、`fontFace`）仍生效。单个 run 可用 `[{ text, options }]` 设置样式。`placeholder` 或 `masterName` 拼错会静默失败（例如在 0,0 产生多余文本框或使用空白版式）。只有 `title`、`body`、`chart` 占位符仅凭名称填充；`addImage({ placeholder })` 只读取 x/y，不读取尺寸，必须传 `w`/`h`，否则是 1" × 1"。`addTable({ placeholder })` 也只读取 x/y，必须传 `w`；自动分页时会忽略占位符并跑出页面，所以还要传 `x`、`y`、`autoPageSlideStartY`（通常同 `y`，或让续页从顶部开始），给版式设置足以避开页脚的 `margin`，并用 `slide.newAutoPagedSlides` 填充续页标题。
6. **版式只是框架，不是“设计灵感”所说的完整布局。** 卡片、图标、数据强调和图片仍需逐页在版式上组合，使用主题色并设置 `objectName`，这样设计灵感才能应用；大多数内容页可基于仅标题版式。
7. **先写文件再应用主题：** `await pres.writeFile({ fileName: "deck.pptx" })`，然后 `await applyTheme("deck.pptx", THEME)`。pptxgenjs 不能写主题色；在此之前 scheme 颜色会解析为 Office 默认调色板。只接受十六进制的选项若传 scheme 颜色会抛错且不改变文件，应修正后重建。

## 编辑已有演示文稿和模板

先选版式：`python scripts/thumbnail.py template.pptx template-thumbs` 生成带标签的网格并打印文件路径；输出 `template-thumbs.jpg`，超过 12 页拆为 `template-thumbs-N.jpg`。**始终传第二个参数并按演示文稿命名。** 默认 `thumbnails` 会让同目录两个演示文稿静默覆盖网格。模板分析可用缩略图，视觉 QA 必须使用[转换为图片](#转换为图片)的全分辨率结果；该脚本只接受 `.pptx`，`.potx` 先复制为 `.pptx` 文件名。结合 `slide_text.py` 把内容映射到模板页，并变换版式，不要让所有章节都落在同一个“标题+项目符号”版式。

```bash
python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall('unpacked')" deck.pptx
# 复制幻灯片或 slideLayoutN.xml；脚本打印新路径
python scripts/add_slide.py unpacked/ slide2.xml --after slide2.xml
# 重排/删除幻灯片：编辑 ppt/presentation.xml 中的 <p:sldIdLst>
# 删除后清理孤儿幻灯片、媒体和关系
python scripts/clean.py unpacked/
# 编辑 ppt/slides/slideN.xml 中的页面内容
# 必须从目录内部打包；先 rm，否则被删除部件会残留
(cd unpacked && rm -f ../out.pptx && zip -XrDy ../out.pptx .)
python scripts/office/validate.py out.pptx --original deck.pptx
```

- **所有结构操作（新增、删除、重排）必须先于内容编辑。** `add_slide.py` 原样复制幻灯片，编辑后再复制会连带复制修改；`clean.py` 会删除不在 `<p:sldIdLst>` 中的任何页面，包括刚写入的页面。
- **不要手工复制幻灯片文件。** `add_slide.py` 完成全部注册并报告产物（如 `Created ppt/slides/slide17.xml from slide2.xml`）。直接处理文件时用 `add_slide.py deck.pptx slide2.xml -o out.pptx`，**必须传 `-o`；缺少输出路径时脚本会拒绝执行，绝不隐式重写输入。** 复制页仍引用源页的图表/SmartArt/嵌入对象部件，而不是克隆，修改其中一页图表会改变另一页。
- **使用 `python-pptx` 时注意三个限制：** 不能复制幻灯片（入口只有 `add_slide(layout)`）；`text_frame.text = "..."` 会把段落压成一个无样式 run，应改为给 `run.text` 赋值；不能读取模板常用的 SVG/EMF（`add_picture` 抛 `UnidentifiedImageError`）。
- 旧 `.ppt` 必须先转换：`python scripts/office/soffice.py --headless --convert-to pptx file.ppt`。`.potx` 解包/打包方式相同，输出仍保留 `.potx` 扩展名。
- 复用模板图标或图片时，复制已经包含它的幻灯片或版式。

填充模板时：

- 编写 XML 转换脚本时使用 `defusedxml.minidom`；通过 `xml.etree.ElementTree` 往返 OOXML 会重写命名空间前缀并损坏演示文稿。
- **模板槽位不等于源条目。** 模板有 4 个团队成员而实际只有 3 个时，删除第 4 人的整个组（图片+文本框），不能只删文字；QA 还要检查孤儿视觉元素。
- 每个列表项一个 `<a:p>`，不要合并成一个段落。复制同级 `<a:pPr>` 保留间距，标题、章节标题和行内标签（`Status:`、`Owner:`）的 `<a:rPr>` 设置 `b="1"`。
- 项目符号尽量继承版式；只有覆盖时才加 `<a:buChar>`、`<a:buAutoNum>`（编号）或 `<a:buNone>`，不要在文字中直接写 `•`。
- 首尾有空格的文字，其 `<a:t>` 必须设置 `xml:space="preserve"`。

## 内容结构与叙事

- **每页只表达一个核心信息。** 整套演示按主题和信息推进。
- **常用金字塔结构：** 先给核心结论，再用执行摘要预览各章节，然后展开章节，最后总结并通常给出下一步。
- **结构匹配篇幅。** 短演示未必需要介绍和结论；长演示可在主题之间加分隔页。
- **围绕用途构建：** 决策、共识、庆祝、解决分歧或开启讨论。
- **围绕使用方式构建：** 现场演示有讲解和讨论，预读材料必须独立承载内容。现场高管演示应少字、高视觉化；详细文字材料适合专家或离线阅读；分析报告偏重图表和表格。
- **现场演示按每页 1.5–2 分钟估算**，并为提问留时间。

## 设计思路

**不要制作无聊幻灯片。** 白底项目符号很难有说服力，可从以下方向为每页选择合适设计。

### 开始前

- **选择鲜明且由内容驱动的调色板**：应让人感觉专属于当前主题；换到任意演示都适用，说明选择不够具体。
- **主色优先而非平均分配**：一种颜色占 60–70%，1–2 个辅助色和一个强调色，不要等权使用所有颜色。
- **明暗对比**：标题和结论页用深色背景，内容页用浅色（“三明治”结构）；也可全深色营造高级感。
- **确定一个视觉母题**：选择一种可识别元素并重复，如圆角图片框或彩色圆形图标。**不要把色条或装饰线当母题**（见避免清单）。

### 调色板

根据主题选色，不要默认通用蓝。以下仅供启发：

| 主题 | 主色 | 辅助色 | 强调色 |
|---|---|---|---|
| **午夜行政风** | `1E2761`（海军蓝） | `CADCFC`（冰蓝） | `FFFFFF`（白） |
| **森林与苔藓** | `2C5F2D`（森林绿） | `97BC62`（苔绿） | `F5F5F5`（米白） |
| **珊瑚活力** | `F96167`（珊瑚红） | `F9E795`（金黄） | `2F3C7E`（海军蓝） |
| **温暖陶土** | `B85042`（陶土） | `E7E8D1`（沙色） | `A7BEAE`（鼠尾草绿） |
| **海洋渐变** | `065A82`（深蓝） | `1C7293`（蓝绿） | `21295C`（午夜蓝） |
| **炭灰极简** | `36454F`（炭灰） | `F2F2F2`（灰白） | `212121`（黑） |
| **青绿信任** | `028090`（青绿） | `00A896`（海沫绿） | `02C39A`（薄荷绿） |
| **莓果奶油** | `6D2E46`（莓果） | `A26769`（灰玫瑰） | `ECE2D0`（奶油） |
| **鼠尾草宁静** | `84B59F`（鼠尾草） | `69A297`（桉叶绿） | `50808E`（石板色） |
| **樱桃大胆** | `990011`（樱桃红） | `FCF6F5`（柔白） | `2F3C7E`（海军蓝） |

### 每一页

**每页都需要视觉元素**：图片、图表、图标或形状；纯文字页容易被遗忘。

**布局选择：**
- 两栏（左文字、右图）
- 图标+文字行（圆形彩色图标、粗体标题、下方说明）
- 2×2 或 2×3 网格（一侧图片，另一侧内容块）
- 半出血图片（左侧或右侧）叠放文字

**数据展示：**
- 大数字强调（60–72pt，配小标签）
- 对比列（前后、优缺点、并列方案）
- 时间线或流程（编号步骤、箭头）

**视觉润色：**
- 章节标题旁使用彩色小圆图标
- 关键数据或标语使用斜体强调

### 字体排印

**写入 `.pptx` 的字体最终由用户的 PowerPoint 渲染，不是由当前环境渲染。** 视觉 QA 通过 LibreOffice 渲染，缺少字体会被替换；替代字体宽度可能不同，因此预览中的溢出或刚好容纳未必等于真实结果。为让 QA 尽可能可信：

- **安全字体**（QA 宽度较可信且 Office 可用）：**Arial、Calibri、Cambria、Times New Roman、Courier New、Bookman Old Style、Century Schoolbook**。正文和所有需要准确适配的位置优先使用。
- **兼顾标题个性与 QA**：标题选安全衬线字体（Cambria、Bookman Old Style、Century Schoolbook），正文配安全无衬线字体（Calibri 或 Arial），既有对比又保留可靠溢出检查。
- **用户指定安全列表外字体**（如 Georgia、Trebuchet MS）时按要求使用，但容器预留约 10% 额外空间，不信任这些位置的 QA 适配结果。用户未指定时正文优先安全字体。
- **QA 不可靠字体**（替代字体宽度不同，溢出检查可能错误）：Georgia、Trebuchet MS、Impact、Arial Black、Garamond、Consolas、Palatino Linotype。Calibri Light 的替换因环境而异，也按不可靠处理；可在预留空间的标题/强调中使用，但不要信任其适配检查。
- **不要默认使用 Aptos**：Office 2023 后的默认字体在这里没有等宽兼容替代，旧 Office 也可能没有，两个环境都不可靠。

| 元素 | 尺寸 |
|---|---|
| 幻灯片标题 | 36–44pt，粗体 |
| 章节标题 | 20–24pt，粗体 |
| 正文 | 14–16pt |
| 注释 | 10–12pt，弱化色 |

### 间距

- 页边距至少 0.5"
- 内容块之间 0.3–0.5"
- 保留留白，不要填满每寸空间

### 避免（常见错误）

- **不要重复同一版式**：在页面间变化分栏、卡片和强调方式。
- **幻灯片标题末尾不要加句号。**
- **同类型标题位置不要漂移**：内容页标题应在每页保持相同位置、字体、尺寸和对齐；章节分隔页等可使用不同样式。
- **图表标签样式不要逐页变化**：全套图表的轴、数据标签使用相同颜色、字体和尺寸；仅在内容需要时变化（如第二坐标轴、深色条带上的高亮系列）。
- **正文不要居中**：段落和列表左对齐，只居中标题。
- **不要缺少尺寸对比**：36pt+ 标题应对比 14–16pt 正文。
- **不要默认蓝色**：颜色应反映具体主题。
- **间距不要随机**：选择 0.3" 或 0.5" 并保持一致。
- **不要只装饰一张幻灯片，其余全是白底文字**：要么形成完整风格，要么整体保持简洁。
- **不要制作纯文字页**：加入图片、图标、图表或其他视觉元素，避免只有标题+项目符号。
- **不要忘记文本框内边距**：文字需要贴合形状或文字边缘时设 `margin: 0`，或计入偏移。
- **不要使用低对比元素**：图标和文字都要明显区别于背景，避免奶油底浅灰字、深色底深灰字。
- **标题下绝对不要加装饰强调线**：这是 AI 幻灯片典型痕迹，应使用留白或背景色。
- **绝对不要添加装饰色条或强调线**：包括横跨页面的页眉/页脚条、竖向侧栏、内容块边缘细条，以及矩形的“单侧边框”。这些像 AI 填充物；需要区分卡片时使用浅背景、阴影或图标，而不是边线。
- **未指定背景时不要默认奶油/米色**：使用白色（`FFFFFF`）或用户品牌色；避免 `F5F5DC`、`FAF0E6`、`FAEBD7`、`FFF8E1`。
- **不得交付文字溢出形状的文件**：放不下时减小字号、拆页或扩大容器，不能裁切或越界。**新建演示文稿不要低于字体表下限**（正文 14pt、注释 10pt）；到下限后应减字、扩大容器或拆页。编辑已有演示文稿/模板时匹配其既有尺寸。

## QA（必须执行）

首次渲染通常会有重叠、溢出、错位等真实问题。找出并修复，只重渲染受影响页面，完成后停止。

### 内容 QA（必须）

```bash
python scripts/slide_text.py output.pptx
```

检查内容缺失、错别字和顺序错误。

**使用模板时检查遗留占位文字：**

```bash
python scripts/slide_text.py output.pptx | grep -iE "\bx{3,}\b|lorem|ipsum|\bTODO|\[insert|this.*(page|slide).*layout"
```

有结果就必须先修复，不能宣布成功。

### 文件 QA（必须）

```bash
python scripts/office/validate.py output.pptx                      # 从零创建
python scripts/office/validate.py output.pptx --original src.pptx  # 从模板创建
```

**模板派生文件始终传 `--original`。** 模板自身可能含 XSD 不接受的部件，裸跑会报告并非你造成的问题，也可能掩盖真实回归。`--original` 以模板为 schema 和幻灯片检查基线，抑制已有错误；关系、内容类型、图表等结构检查不应用此基线，模板继承的问题也会报告，需要分别判断。

pptxgenjs 可能生成 PowerPoint 拒绝但其他工具接受的图表 XML：python-pptx 能打开、LibreOffice 能渲染、XSD 也可能通过。验证器会指出每类问题的修复方式，应在生成器修复并重建。

**通过不代表文件一定有效：** `validate.py` 无法发现 PowerPoint 的所有修复场景（例如图表元素重复超限仍可能通过）。从模板页删除带动画的形状时，还要删除该页 `<p:timing>`（动画随之移除），否则 PowerPoint 可能提出修复。

### 视觉 QA（必须）

按[转换为图片](#转换为图片)把每页转成图片并逐页检查。长时间看生成代码后容易只看到预期而非实际结果，应重新阅读图片；可用独立子 Agent 辅助。重点检查：

- **文字溢出文本框或被页面/形状边界裁切——优先检查。** 这是最常见且始终可见的问题。字体属于 QA 不可靠列表时预览只是近似，应依靠预留的约 10% 空间，而不是表面刚好容纳。
- 元素重叠（文字穿过形状、线条穿过文字、元素堆叠）
- 来源引用或页脚与上方内容碰撞
- 元素过近（间隙 < 0.3"）或卡片/章节几乎相贴
- 间隙不均（一处大片空白、另一处拥挤）
- 页面边距不足（< 0.5"）
- 列或同类元素未对齐
- 低对比文字（奶油底浅灰等）
- 文字替换后模板装饰错位，例如标题下划线仍按一行定位而标题已换成两行
- 低对比图标（深色底深色图标，缺少对比圆底）
- 文本框过窄导致过度换行
- 同类型标题高度不同或图表标签跨页变化；应与同套其他页比较，而不只是单页检查
- 单词或数字跨行断裂，或数字与单位分开（“26”在一行，“M”在下一行）
- 遗留占位内容

## 转换为图片

把演示文稿转换为逐页图片进行视觉检查：

```bash
python scripts/office/soffice.py --headless --convert-to pdf output.pptx
rm -f slide-*.jpg
pdftoppm -jpeg -r 150 output.pdf slide
ls -1 "$PWD"/slide-*.jpg
```

**把上面打印的绝对路径直接交给图片查看工具。** `rm` 用于清理旧渲染。`pdftoppm` 按页数补零：少于 10 页为 `slide-1.jpg`，10–99 页为 `slide-01.jpg`，100+ 页为 `slide-001.jpg`。

**修复后必须重跑上述四条命令**；只有重新从修改后的 `.pptx` 生成 PDF，`pdftoppm` 才能反映变化。

## 依赖

`pptxgenjs`（可选 npm Office 运行时）· `python-pptx`、`Pillow`、`defusedxml`、`lxml`（可选 Python 运行时）· LibreOffice（`soffice`）· `pdftoppm`（Poppler）。使用 `office doctor` 诊断，不得自动安装。
