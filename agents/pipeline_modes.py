VALID_MODES = ("research", "full")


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
        return list(agents)

    allowed = set(RESEARCH_AGENTS)
    return [agent for agent in agents if agent in allowed]
