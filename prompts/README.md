# Prompts

AI 生成 Prompt 库 — 按功能分类管理所有 Prompt 模板。

```
prompts/
├── image/          # 图片生成（主图、详情页模块）
├── video/          # 视频生成（10 秒展示视频）
├── research/       # 竞品分析、产品识别、参数提取
├── translation/    # 多语言翻译（英文、日文）
└── copywriting/    # 文案生成（标题、卖点、详情）
```

## 工作流对应

| 流程步骤 | Prompt 目录 |
|----------|-------------|
| AI 识别产品 | `research/` |
| AI 提取参数 | `research/` |
| AI 分析竞品 | `research/` |
| AI 总结卖点 | `copywriting/` |
| AI 生成文案 | `copywriting/` |
| AI 生成图片 | `image/` |
| AI 生成视频 | `video/` |
| 多语言翻译 | `translation/` |

## Prompt 文件格式

每个 Prompt 文件包含：

```markdown
# Prompt 名称

## 用途
## 输入变量
## Prompt 模板
## 输出格式
## 示例
```
