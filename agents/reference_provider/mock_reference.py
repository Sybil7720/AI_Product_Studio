import hashlib


PLATFORM_DATA = {
    "Google": ("Open Web", "USD", "US"),
    "Amazon US": ("Northstar", "USD", "US"),
    "Amazon JP": ("Hikari", "JPY", "JP"),
    "eBay": ("Market Select", "USD", "US"),
    "1688": ("源创工厂", "CNY", "CN"),
}


def _reference_id(platform, query, index):
    value = f"{platform}|{query}|{index}".encode("utf-8")
    return "ref_" + hashlib.sha256(value).hexdigest()[:20]


def search(query, platform=None, top_k=10):
    platform = platform or "Google"
    brand, currency, country = PLATFORM_DATA.get(
        platform,
        ("Independent", "USD", ""),
    )
    count = max(0, min(int(top_k), 2))
    results = []
    for index in range(count):
        reference_id = _reference_id(platform, query, index)
        results.append(
            {
                "reference_id": reference_id,
                "title": f"{query} — reference {index + 1}",
                "platform": platform,
                "brand": brand if index == 0 else "",
                "price": round(19.9 + index * 13.5, 2),
                "currency": currency,
                "rating": 4.7 if index == 0 else 4.2,
                "reviews": 860 if index == 0 else 125,
                "url": f"https://example.com/reference/{reference_id}",
                "image_url": f"https://example.com/images/{reference_id}.jpg",
                "thumbnail_url": f"https://example.com/thumbs/{reference_id}.jpg",
                "country": country,
                "matched_query": query,
                "match_type": "same",
                "source_type": "listing",
            }
        )
    return results
