# Canonical regression suite

仓库内 pytest 测试描述当前已验收的 canonical behavior。测试默认断开外部
网络、清除真实 Provider 凭证并强制 Mock Provider，因此不会调用 Gemini、
OpenAI、Replicate、SerpAPI 或 Cloudinary。

运行：

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
```

会写 runtime 的测试只使用 `__canonical_test_` 前缀产品，并在 teardown 清理。
session guard 会校验所有 tracked `products/` 文件在测试前后哈希不变。

覆盖范围包括 Product Context、Research/Content/Media neutralization、Modern
Design/Delivery/Export/Listing、Optional Video、Dashboard、repo-root path/startup
和 error sanitization。Design Memory migration 回归还会验证 missing-file lazy
initialization、existing-runtime preservation、atomic failure 与 runtime ignore。

`agents/test_registry_agents.py` 是历史手工 registry runner，不属于 canonical
pytest suite，可能执行 Agent/Provider；不要在日常或 CI 回归中运行它。
