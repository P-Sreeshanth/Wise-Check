"""
ABLATION: VERIFICATION-ONLY variant
Tests ground-truth verification WITHOUT MOE routing or judge.
Uses general expert only + verification against FEVER.
Baseline for comparing verification loop benefit.
"""

from app.experts import run_expert
from app.retrieval import retrieve_evidence
from app.schemas import ExpertDecision, FactCheckResponse, EvidenceItem
from app.knowledge_base import get_fact_store
from app.verification_loop import run_multi_agent_verification


async def check_claim(claim: str) -> FactCheckResponse:
    """
    ABLATION: Verification only - single general expert + ground truth verification, no MOE or judge.
    """
    # Skip routing - just use general expert
    selected = ["general"]
    weights = {"general": 1.0}

    try:
        evidence = await retrieve_evidence(claim, selected)
    except Exception as e:
        print(f"Retrieval error: {e}")
        evidence = [EvidenceItem(source="Error", title="Retrieval Failed", snippet=str(e), url="#")]

    try:
        decisions = [await run_expert("general", claim, evidence)]
    except Exception as e:
        print(f"Expert error: {e}")
        decisions = [
            ExpertDecision(
                expert="general",
                verdict="INSUFFICIENT_EVIDENCE",
                confidence=0,
                rationale=f"Error: {str(e)}"
            )
        ]

    # Get ground truth and verify
    fact_store = get_fact_store()
    ground_truth_lookup = await fact_store.lookup_fact(claim)
    verification_info = await run_multi_agent_verification(claim, decisions, ground_truth_lookup)

    # Use verification signal to adjust confidence
    verdict = decisions[0].verdict
    confidence = decisions[0].confidence

    if ground_truth_lookup["status"] == "found" and ground_truth_lookup["confidence"] >= 0.85:
        gt_verdict = ground_truth_lookup["verdict"]
        if verification_info["consensus"]:
            # Expert aligns with ground truth
            verdict = gt_verdict
            confidence = min(ground_truth_lookup["confidence"] * 100, 95)
        else:
            # Expert disagrees with ground truth
            confidence = max(confidence * 0.6, 20)
            if gt_verdict == "FALSE":
                verdict = "FALSE"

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
