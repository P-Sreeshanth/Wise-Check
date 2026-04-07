"""
ABLATION: MOE-ONLY variant
Tests expert routing and aggregation WITHOUT verification loop or judge.
Baseline for comparing pure mixture-of-experts benefit.
"""

from collections import defaultdict

from app.experts import run_expert
from app.retrieval import retrieve_evidence
from app.router import route_claim, top_experts
from app.schemas import ExpertDecision, FactCheckResponse, VerdictLabel, EvidenceItem


def _aggregate(decisions: list[ExpertDecision], weights: dict[str, float]) -> tuple[VerdictLabel, float]:
    score = defaultdict(float)
    weighted_conf = 0.0
    weight_sum = 0.0

    for d in decisions:
        w = weights.get(d.expert, 0.0)
        score[d.verdict] += w * (d.confidence / 100.0)
        weighted_conf += w * d.confidence
        weight_sum += w

    if not score:
        return "INSUFFICIENT_EVIDENCE", 0.0

    verdict = max(score.items(), key=lambda item: item[1])[0]
    confidence = weighted_conf / weight_sum if weight_sum else 0.0
    return verdict, round(confidence, 2)


async def check_claim(claim: str) -> FactCheckResponse:
    """
    ABLATION: MOE only - route to experts and aggregate, no verification or judge.
    """
    weights = route_claim(claim)
    selected = top_experts(weights, top_k=4)

    try:
        evidence = await retrieve_evidence(claim, selected)
    except Exception as e:
        print(f"Retrieval error: {e}")
        evidence = [EvidenceItem(source="Error", title="Retrieval Failed", snippet=str(e), url="#")]

    try:
        decisions = [await run_expert(expert, claim, evidence) for expert in selected]
    except Exception as e:
        print(f"Expert error: {e}")
        decisions = [
            ExpertDecision(
                expert=selected[0] if selected else "general",
                verdict="INSUFFICIENT_EVIDENCE",
                confidence=0,
                rationale=f"Error: {str(e)}"
            )
        ]

    # Simple aggregation - no verification or judge
    verdict, confidence = _aggregate(decisions, weights)

    return FactCheckResponse(
        claim=claim,
        verdict=verdict,
        confidence=confidence,
        routed_experts=selected,
        expert_weights=weights,
        evidence=evidence,
        expert_decisions=decisions,
        debate=None,
    )
