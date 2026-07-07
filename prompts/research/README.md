# Research Prompts

研究分析 Prompt — 产品识别、参数提取、竞品分析。

## Prompt 列表

| Prompt | 用途 | 状态 |
|--------|------|------|
| `product-recognize` | 视觉识别产品类别和特征 | ⬜ |
| `params-extract` | 从图片和文本提取产品参数 | ⬜ |
| `competitor-search` | 搜索同类竞品 | ⬜ |
| `competitor-analyze` | 分析竞品内容策略 | ⬜ |
| `market-insights` | 品类市场洞察 | ⬜ |

## 输入变量

| 变量 | 说明 |
|------|------|
| `{{product_image}}` | 产品图片 |
| `{{product_name}}` | 产品名称 |
| `{{user_params}}` | 用户提供的参数 |
| `{{category}}` | 产品类别 |

## 输出格式

- 产品识别 → JSON（类别、标签、特征）
- 参数提取 → JSON（尺寸、重量、材料、规格）
- 竞品分析 → Markdown（Top 5 竞品摘要）

## Prompt 文件

<!-- 在此添加研究 Prompt 文件 -->
