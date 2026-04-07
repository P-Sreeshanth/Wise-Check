"""
ABLATION: JUDGE-ONLY variant
Tests judge arbitration WITHOUT verification loop.
Routes to experts and always uses judge for final decision, no ground truth consideration.
Baseline for comparing judge benefit on pure expert disagreement.
"""

from collections import defaultdict

from app.experts import run_expert
from app.retrieval import retrieve_evidence
from app.router import route_claim, top_experts
from app.schemas import ExpertDecision, FactCheckResponse, VerdictLabel, EvidenceItem, DebateRound
from app.judge_expert import judge_expert_debate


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
    ABLATION: Judge only - route to MOE experts, aggregate, then ALWAYS use judge.
    No verification loop, no ground truth consideration.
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

    # Always use judge (even with consensus)
    pro_decision = decisions[0]
    con_decision = decisions[1] if len(decisions) > 1 else decisions[0]
    
    try:
        judge_result = await judge_expert_debate(claim, pro_decision, con_decision, evidence)
        debate = DebateRound(
            pro_verdict=pro_decision.verdict,
            pro_expert=pro_decision.expert,
            pro_rationale=pro_decision.rationale,
            con_verdict=con_decision.verdict,
            con_expert=con_decision.expert,
            con_rationale=con_decision.rationale,
            judge_verdict=judge_result["verdict"],
            judge_confidence=judge_result["confidence"],
            judge_rationale=judge_result["rationale"]
        )
        verdict = judge_result["verdict"]
        confidence = judge_result["confidence"]
    except Exception as e:
        print(f"Judge error: {e}")
        # Fall back to aggregated verdict
        verdict, confidence = _aggregate(decisions, weights)
        debate = None

    return FactCheckResponse(
        claim=claim,
        verdict=verdict,
        confidence=confidence,
        routed_experts=selected,
        expert_weights=weights,
        evidence=evidence,
        expert_decisions=decisions,
        debate=debate,
    )
