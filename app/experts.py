from app.llm_client import LLMClient
from app.schemas import EvidenceItem, ExpertDecision, ExpertName
from app.graph_rag import generate_graph_signal


SYSTEM_PROMPT = (
    "You are a strict fact-checking expert. Use only provided evidence. "
    "If evidence is weak, return INSUFFICIENT_EVIDENCE. "
    "Always respond with ONLY a JSON object (no markdown, no extra text) containing: "
    "{\"verdict\": \"TRUE|FALSE|PARTIALLY_TRUE|INSUFFICIENT_EVIDENCE\", \"confidence\": 0-100, \"rationale\": \"...\"}"
)


EXPERT_INSTRUCTIONS = {
    "medical": "You are a medical and health expert. Evaluate claims about health, medicine, diseases, treatments, and wellness based on medical evidence and scientific research.",
    "science": "You are a science expert. Evaluate claims about physics, chemistry, biology, and natural phenomena based on scientific principles and research.",
    "technology": "You are a technology expert. Evaluate claims about computers, AI, software, internet, and technological innovations based on technical knowledge.",
    "economics": "You are an economics expert. Evaluate claims about markets, finance, trade, and economic indicators based on economic principles and data.",
    "history": "You are a history expert. Evaluate claims about historical events, figures, dates, and historical accuracy based on documented history.",
    "environment": "You are an environmental expert. Evaluate claims about climate, ecology, sustainability, and environmental issues based on scientific evidence.",
    "general": "You are a general knowledge expert. Evaluate claims about common facts and general information based on reliable sources and logical reasoning.",
}


def _get_expert_instruction(expert: ExpertName) -> str:
    return EXPERT_INSTRUCTIONS.get(expert, EXPERT_INSTRUCTIONS["general"])


def _format_evidence(evidence: list[EvidenceItem]) -> str:
    if not evidence:
        return "No evidence found."
    lines = []
    for idx, item in enumerate(evidence, start=1):
        trust_display = f" (trust: {item.trust_score})" if hasattr(item, 'trust_score') and item.trust_score else ""
        lines.append(f"{idx}. [{item.source}] {item.title} | {item.snippet}{trust_display} | {item.url}")
    return "\n".join(lines)


async def run_expert(expert: ExpertName, claim: str, evidence: list[EvidenceItem], graph_signal: str = None) -> ExpertDecision:
    client = LLMClient()
    
    # Include graph-based contradiction signals
    graph_section = ""
    if graph_signal:
        graph_section = f"\n\nKNOWLEDGE GRAPH CHECK:\n{graph_signal}\n"
    
    prompt = (
        f"{_get_expert_instruction(expert)}\n\n"
        f"Claim: {claim}\n"
        f"Evidence:\n{_format_evidence(evidence)}"
        f"{graph_section}"
        f"\nRespond with JSON: {{\"verdict\": \"TRUE|FALSE|PARTIALLY_TRUE|INSUFFICIENT_EVIDENCE\", \"confidence\": 0-100, \"rationale\": \"...\"}}"
    )

    result = await client.reason(SYSTEM_PROMPT, prompt)
    return ExpertDecision(
        expert=expert,
        verdict=result["verdict"],
        confidence=float(result["confidence"]),
        rationale=result["rationale"],
    )
