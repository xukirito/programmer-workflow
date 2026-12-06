# 原型设计 · UI、美术与模型方向

需要视觉或交互设计时，不只给文字描述：使用共享 renderer 生成可评审 HTML，让用户能指认具体元素。

## 触发范围

- UI/UX、页面、仪表盘、流程、导航、设计系统；
- logo、icon、颜色、字体、品牌气质；
- 美术方向、风格帧、材质灯光、剪影、3D 模型概念；
- “先做个原型看看 / 给我几个方向”。

## 需求与方向

先读取现有界面和参考图，按全员总则在一轮问全未知项，包括平台/视口、受众、必须保留内容、品牌约束、布局、交互和验收。用户授权“你决定”时列出假设，不追问无意义色号。

提供 2–3 个信息架构或视觉语言真正不同的方向，例如：

- 指挥台 vs 平静工作台的信息密度；
- 内部工具 vs 独立产品的品牌气质；
- 桌面优先 vs 移动优先；
- 深色技术风 vs 纸感暖色 vs 高对比。

不能只换 accent color。用户已明确唯一方向时不强行增加方案。

## Spec 示例

```json
{
  "project": {
    "name": "Acme Console",
    "tagline": "一句话定位",
    "summary": "这段原型想验证什么。",
    "language": "zh-CN",
    "confidence": "medium",
    "source": "用户描述 + 参考图"
  },
  "brief": {
    "goal": "用户要完成的核心任务。",
    "audience": "谁在什么场景用。",
    "platform": "桌面 Web / 移动 / 桌面应用",
    "constraints": ["必须保留的字段", "不能引入的东西"],
    "success_criteria": ["用户能在 30 秒内完成 X"]
  },
  "assumptions": ["用户主要在大屏工作", "首版不做多人协作"],
  "directions": [
    {
      "id": "A",
      "name": "指挥台 · Mission Control",
      "thesis": "为什么这个方向成立。",
      "when_to_use": "适合的场景和用户。",
      "palette": [{"name": "背景", "hex": "#0a0f1d", "role": "background"}],
      "typography": [{"name": "标题", "family": "Segoe UI", "size": "24px", "weight": "700"}],
      "screens": [
        {
          "id": "dashboard",
          "name": "控制台",
          "device": "desktop",
          "html": "<div style=\"padding:32px\">…</div>",
          "notes": ["首屏第一任务是审批"]
        }
      ],
      "components": ["KPI 卡", "审批行", "状态标签"],
      "motion": "只做 hover 与淡入，不做大幅位移。",
      "risks": ["深色长时间使用可能疲劳"]
    }
  ],
  "questions": [],
  "review_prompts": ["哪个方向更适合每天使用？", "首屏最想先看到什么？"]
}
```

## Screen HTML 安全与内容

- `html` 插入设备框，使用 inline style 或唯一前缀的 `<style>`。
- 禁止 `<script>`、`<iframe>`、inline `on*` 和 `javascript:`；renderer 会清理，但不能依赖清理代替设计。
- 不加载外部图片、字体或 CDN；可用 CSS、inline SVG 和系统字体。
- 桌面约 1280×720、平板 834×1112、手机 390×844；不同平台分别设计，不机械挤压。
- 使用真实领域内容，不写 Lorem ipsum；一个 screen 聚焦一个场景，多个状态拆成多个 screen。
- 可复用 `wc-card`、`wc-btn`、`wc-badge`、`wc-chip`、`wc-meta`、`wc-grid`、`wc-input`、`wc-table`；自定义类使用唯一前缀。

## 美术与模型方向

HTML 原型不是最终 3D 资产。应包含：

- moodboard 4–8 个视觉块；
- 背景、表面、强调、警示、材质五类以上色板；
- 标题/正文/等宽字体层级；
- 形状语言、剪影草图、圆角与边缘处理；
- 材质、光照、环境色和参考方向；
- 拓扑、绑定、材质、纹理等生产说明。

明确标注“这是视觉方向原型，不是最终资产”。

## 渲染与评审

```bash
python "<skill>/scripts/companion.py" prototype --host <host> --spec design.json --out Prototype.html
```

告知用户打开 HTML 后可以切换方向/视口、使用标注模式、通过或请求修改，并导出评审 JSON。评审状态按 spec hash 存在 localStorage。

收到反馈后按方向和 screen 分组，先处理阻断项，保持已选方向并说明修改；未经确认不静默换方向。

## 反模式

- 多个方向只是换颜色；
- 假图表没有单位或标签；
- 把静态 mock 称为完整交互；
- 忘记用户必须保留的内容；
- 首屏堆叠所有功能；
- 直接把原型当作最终项目代码。
