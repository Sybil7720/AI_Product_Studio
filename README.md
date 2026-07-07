# AI Product Studio

AI 电商产品内容生成系统 — 上传产品素材，一键生成 1688 主图、详情页、展示视频和中文文案。

## 项目简介

帮助电商卖家从产品图片和参数，自动完成识别、竞品分析、卖点提炼，并生成可直接上架的电商内容。

**MVP 目标：** 1688 平台 · 中文 · 主图 + 详情页 + 10 秒视频

## 输入 / 输出

| 输入 | 输出（MVP） |
|------|-------------|
| 产品图片 | 1688 主图 |
| 产品参数 | 1688 详情页（10 模块） |
| 产品名称 | 10 秒产品展示视频 |
| | 中文文案 |

## 工作流程

```
上传产品 → AI 识别 → 提取参数 → 分析竞品 → 总结卖点
    → 生成文案 → 生成图片 → 生成视频 → 导出
```

## 详情页模块（1688）

| # | 模块 |
|---|------|
| ① | Banner / 产品主图 |
| ② | 产品展示 |
| ③ | 尺寸 |
| ④ | 参数 |
| ⑤ | 重量 |
| ⑥ | 材料 |
| ⑦ | 使用步骤 |
| ⑧ | 使用场景（含 Before/After，无可对比场景则跳过） |
| ⑨ | 包装 |
| ⑩ | 注意事项 |

## 未来平台

Amazon · Alibaba · Shopify · eBay · TikTok Shop

## 项目结构

```
AI_Product_Studio/
├── config/                # 配置文件
├── docs/
│   ├── PRD_v1.md
│   ├── roadmap.md
│   └── changelog.md
├── references/
│   ├── amazon/
│   ├── 1688/
│   ├── alibaba/
│   ├── ebay/
│   └── google/
├── templates/
│   ├── 1688/
│   ├── amazon/
│   ├── alibaba/
│   └── video/
├── prompts/
│   ├── image/
│   ├── video/
│   ├── research/
│   ├── translation/
│   └── copywriting/
├── tests/                 # 测试
├── src/                   # 应用代码（待开发）
└── README.md
```

## 文档

- [PRD v1 — 产品需求文档](docs/PRD_v1.md)
- [Roadmap — 产品路线图](docs/roadmap.md)
- [Changelog — 变更日志](docs/changelog.md)

## 状态

| 阶段 | 状态 |
|------|------|
| PRD | ✅ 进行中 |
| 架构设计 | ⬜ 待开始 |
| MVP 开发 | ⬜ 待开始 |

## License

TBD
