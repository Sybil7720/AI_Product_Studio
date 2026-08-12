# Config

项目配置文件 — 平台规范、AI 模型、环境变量。

## 文件说明

| 文件 | 用途 |
|------|------|
| `settings.yaml` | 全局设置（输出路径、超时、并发） |
| `platforms.yaml` | 各平台内容规范（1688、Amazon 等） |
| `models.yaml` | AI 模型配置（LLM、图片、视频） |
| `.env.example` | 环境变量模板（API Keys） |

## 使用方式

```bash
cp ../.env.example ../.env
# 编辑仓库根目录 .env，只填写需要启用的 Provider 凭证
```

## 注意事项

- **不要** 将 `.env` 提交到 git
- 平台规范变更时更新 `platforms.yaml`
- 模型切换时更新 `models.yaml`
