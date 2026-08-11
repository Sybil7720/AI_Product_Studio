"""Deterministic Mock implementation of the Listing Rewrite provider contract."""

import json


SCENARIOS = (
    "success",
    "unsupported_claim",
    "material_escalation",
    "compatibility_expansion",
    "number_injection",
    "malformed_json",
    "missing_point",
    "extra_point",
    "duplicate_point",
    "unknown_point",
    "empty_text",
    "provider_exception",
    "timeout",
)


class MockRewriteProvider:
    provider_name = "mock"

    def __init__(self, scenario="success", model="mock-rewrite-v1"):
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown Mock Rewrite scenario: {scenario}")
        self.scenario = scenario
        self.model = model

    def rewrite(self, input_envelope):
        if self.scenario == "provider_exception":
            raise RuntimeError("Mock Rewrite provider exception")
        if self.scenario == "timeout":
            raise TimeoutError("Mock Rewrite provider timeout")

        points = [
            {
                "point_id": item.get("point_id", ""),
                "rewritten_text": item.get("current_text", ""),
            }
            for item in input_envelope.get("selling_points", [])
        ]
        output = {
            "schema_version": "2.0",
            "title": {
                "rewritten_text": input_envelope.get("title", {}).get("current_text", "")
            },
            "selling_points": points,
        }

        if self.scenario == "unsupported_claim" and points:
            points[0]["rewritten_text"] = f"{points[0]['rewritten_text']} 强劲吸力 快速充电"
        elif self.scenario == "material_escalation":
            output["title"]["rewritten_text"] = output["title"]["rewritten_text"].replace(
                "碳纤维纹理", "真碳纤维"
            )
            if output["title"]["rewritten_text"] == input_envelope.get("title", {}).get("current_text", ""):
                output["title"]["rewritten_text"] += " 真碳纤维"
        elif self.scenario == "compatibility_expansion" and points:
            target = next(
                (item for item in points if "适用于" in item["rewritten_text"]), points[0]
            )
            target["rewritten_text"] = "适用于 BMW 全系"
        elif self.scenario == "number_injection" and points:
            target = next(
                (item for item in points if "usb" in item["rewritten_text"].casefold()), points[0]
            )
            target["rewritten_text"] = "支持20W快充"
        elif self.scenario == "missing_point" and points:
            points.pop()
        elif self.scenario == "extra_point":
            points.append({"point_id": "point_extra", "rewritten_text": "额外卖点"})
        elif self.scenario == "duplicate_point" and points:
            points.append(dict(points[0]))
        elif self.scenario == "unknown_point" and points:
            points[0]["point_id"] = "point_unknown"
        elif self.scenario == "empty_text":
            if points:
                points[0]["rewritten_text"] = ""
            else:
                output["title"]["rewritten_text"] = ""

        provider_output = "{not valid json" if self.scenario == "malformed_json" else output
        return {
            "output": provider_output,
            "provider": self.provider_name,
            "model": self.model,
            "usage": {},
            "request_id": f"mock-{self.scenario}",
            "latency_ms": 0.0,
        }
