# AI Product Studio

AI Product Studio 是一个以证据为边界的电商产品工作台：从产品资料出发，完成
Research、Reference Intelligence、Design、Validation、Delivery 与 Publish 准备。
Dashboard 是日常入口，Mock Provider 是默认的安全开发模式。

## Requirements

- Python 3.10+
- Pillow 是核心依赖，不作为可选功能降级

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

开发与测试额外安装：

```bash
pip install -r requirements-dev.txt
```

## Environment

可选创建本地配置：

```bash
cp .env.example .env
```

`.env` 和 API Key 不是 Mock workflow 或 Dashboard 启动的硬要求。缺少凭证时，
OpenAI、Gemini、SerpAPI、Cloudinary 与 Replicate 只影响对应的可选功能，不阻止
主 Dashboard。不要提交 `.env` 或任何真实凭证。

## Start

```bash
streamlit run app.py
```

路径由源码位置解析，因此也支持从非 repo-root CWD 启动 `app.py`。

Dashboard 包含五个 Workspace：

- Home
- Product
- References
- Design
- Publish

当前 canonical 主链：

```text
Product → Research → References → Design → Validate → Deliver → Publish
```

Modern Design 是 canonical image workflow；Modern Listing 是 canonical listing
workflow。Full Production 属于 Optional / Advanced，当前 active chain 为 24 个
Agent，不会自动执行 Legacy Image/Video generation。Modern Optional Video 必须由
用户显式确认后运行。

## Providers

| 能力 | 默认状态 | 可选真实 Provider |
|---|---|---|
| Research / development | Mock | feature-specific configuration |
| Listing Rewrite | Mock | OpenAI |
| Vision / Design Image | Mock | Gemini |
| Reference Search | Mock | SerpAPI |
| Lens image hosting | Mock | Cloudinary |
| Optional Video | Mock + explicit confirmation | Replicate |

Real Replicate Video validation 仍为 **BLOCKED / PENDING**：generation request 的
bounded timeout 尚无法证明。不要把当前 adapter 状态理解为已可安全执行真实视频。

Legacy components 因兼容与历史原因仍保留在仓库，但不属于 canonical
Product → Publish 路径。

## Tests

```bash
python3 -m pytest
```

Canonical suite 不依赖 `/private/tmp` 历史脚本，默认零 API，覆盖 Product Context、
Research/Content/Media neutrality、Design workflow、Delivery/Export、Listing、
Optional Video、Dashboard、paths/startup、Design Memory migration 与 error safety。

更多状态与边界见 [V2.2 Release Readiness](docs/V2.2_RELEASE_READINESS.md)。
