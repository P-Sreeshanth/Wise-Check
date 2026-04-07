from app.schemas import ExpertName


MEDICAL_KEYWORDS = {
    "coffee", "health", "disease", "treatment", "cure", "drug", "medicine",
    "vaccine", "virus", "cancer", "symptom", "therapy", "pain", "mood",
    "depression", "anxiety", "mental", "sleep", "weight", "diet", "nutrition"
}

SCIENCE_KEYWORDS = {
    "study", "research", "physics", "chemistry", "biology", "atom",
    "molecule", "theory", "law", "gravity", "energy", "quantum",
    "planet", "star", "universe", "climate"
}

TECHNOLOGY_KEYWORDS = {
    "ai", "computer", "software", "blockchain", "internet", "5g",
    "robot", "algorithm", "data", "hack", "cyber", "app", "tech",
    "code", "programming", "system", "network"
}

ECONOMICS_KEYWORDS = {
    "economy", "market", "stock", "price", "inflation", "gdp",
    "trade", "tax", "wage", "profit", "business", "investment",
    "currency", "bank", "finance", "money"
}

HISTORY_KEYWORDS = {
    "history", "war", "battle", "president", "king", "empire",
    "ancient", "medieval", "century", "era", "historical", "event",
    "revolution", "treaty", "founded"
}

ENVIRONMENT_KEYWORDS = {
    "climate", "environment", "pollution", "carbon", "greenhouse",
    "ocean", "forest", "extinction", "species", "ecosystem",
    "sustainable", "green", "waste", "recycling"
}

POLITICS_KEYWORDS = {
    "election", "president", "minister", "parliament", "policy",
    "government", "senate", "vote", "party", "political"
}


def route_claim(claim: str) -> dict[ExpertName, float]:
    """Route claim to relevant experts using keyword matching."""
    text = claim.lower()
    weights: dict[ExpertName, float] = {
        "medical": 0.0,
        "science": 0.0,
        "technology": 0.0,
        "economics": 0.0,
        "history": 0.0,
        "environment": 0.0,
        "general": 0.0,
    }

    # Count keyword matches for each domain
    weights["medical"] = sum(1 for k in MEDICAL_KEYWORDS if k in text)
    weights["science"] = sum(1 for k in SCIENCE_KEYWORDS if k in text)
    weights["technology"] = sum(1 for k in TECHNOLOGY_KEYWORDS if k in text)
    weights["economics"] = sum(1 for k in ECONOMICS_KEYWORDS if k in text)
    weights["history"] = sum(1 for k in HISTORY_KEYWORDS if k in text)
    weights["environment"] = sum(1 for k in ENVIRONMENT_KEYWORDS if k in text)
    weights["general"] = 1.0  # Always include general

    total = sum(weights.values())

    if total == 0:
        weights["general"] = 1.0
        total = 1.0

    # Normalize weights
    normalized: dict[ExpertName, float] = {}
    for k, v in weights.items():
        normalized[k] = round(v / total, 3) if total > 0 else 0.0

    return normalized


def top_experts(weights: dict[ExpertName, float], top_k: int = 3) -> list[ExpertName]:
    """Get top K experts by weight, filter out zeros."""
    filtered = [(k, v) for k, v in weights.items() if v > 0]
    sorted_experts = sorted(filtered, key=lambda x: x[1], reverse=True)
    return [x[0] for x in sorted_experts[:top_k]]
