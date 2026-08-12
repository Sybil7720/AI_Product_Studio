VALID_MODES = ("research", "full")


# Legacy image production is superseded by the guarded Design Studio. Video
# generation remains an explicit future workflow; only deterministic video
# planning stays in the automatic Full pipeline.
FULL_EXCLUDED_AGENTS = {
    "image_agent",
    "image_generator_agent",
    "image_api_agent",
    "image_quality_agent",
    "video_api_agent",
    "video_quality_agent",
}


RESEARCH_AGENTS = (
    "product_init_agent",
    "product_vision_agent",
    "research_agent",
    "search_agent",
    "competitor_agent",
    "image_analysis_agent",
    "product_score_agent",
    "market_research_agent",
    "review_mining_agent",
    "pricing_agent",
    "decision_agent",
)


def select_agents(agents, mode):
    if mode not in VALID_MODES:
        raise ValueError(f"Unknown pipeline mode: {mode}")

    if mode == "full":
        return [agent for agent in agents if agent not in FULL_EXCLUDED_AGENTS]

    allowed = set(RESEARCH_AGENTS)
    return [agent for agent in agents if agent in allowed]
