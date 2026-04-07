"""
CONFIDENCE-CASCADING PIPELINE
Novel adaptive fact-verification approach that routes claims through tiers
based on confidence thresholds, minimizing computation while maximizing accuracy.

Tier 1: FEVER Lookup (instant, if confidence >= 85%)
Tier 2: LLM Reasoning (30s, if confidence >= 75%)
Tier 3: Full Pipeline (60s, always completes)
"""

from collections import defaultdict
from app.experts import run_expert
from app.retrieval import retrieve_evidence
from app.router import route_claim, top_experts
from app.schemas import ExpertDecision, FactCheckResponse, VerdictLabel, EvidenceItem, DebateRound
from app.judge_expert import detect_disagreement, judge_expert_debate
from app.knowledge_base import get_fact_store
from app.verification_loop import run_multi_agent_verification


def _aggregate(decisions: list[ExpertDecision], weights: dict[str, float]) -> tuple[VerdictLabel, float]:
    """Aggregate expert decisions with weighted scoring."""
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


async def check_claim_cascading(claim: str) -> FactCheckResponse:
    """
    Confidence-cascading pipeline: adaptive depth based on certainty.
    
    Returns early if confident enough, escalates to deeper reasoning if uncertain.
    
    Cascade Logic:
    - Tier 1: FEVER lookup (if confidence >= 85% → stop)
    - Tier 2: LLM reasoning (if confidence >= 75% → stop)
    - Tier 3: Full MOE + Judge (always completes)
    
    Response Includes:
    - Which tier provided the answer
    - Confidence score at each relevant tier
    - Why we escalated (if we did)
    """
    
    # ============================================================================
    # TIER 1: FEVER FAST-PATH (Threshold: 85%)
    # ============================================================================
    fact_store = get_fact_store()
    ground_truth_lookup = await fact_store.lookup_fact(claim)
    
    tier_info = {
        "tier_used": None,
        "fever_confidence": 0.0,
        "llm_confidence": 0.0,
        "final_confidence": 0.0,
        "escalation_reason": None,
    }
    
    # Check if FEVER has high-confidence answer
    if ground_truth_lookup["status"] == "found" and ground_truth_lookup["confidence"] >= 0.85:
        # ✅ FEVER is confident enough → STOP HERE (Tier 1 answer)
        tier_info["tier_used"] = "FEVER_FAST_PATH"
        tier_info["fever_confidence"] = ground_truth_lookup["confidence"]
        tier_info["final_confidence"] = round(ground_truth_lookup["confidence"] * 100, 2)
        
        return FactCheckResponse(
            claim=claim,
            verdict=ground_truth_lookup["verdict"],
            confidence=tier_info["final_confidence"],
            routed_experts=[],  # No MOE routing needed
            expert_weights={},
            evidence=[
                EvidenceItem(
                    source="Cascade Path: FEVER_FAST_PATH",
                    title="Cascade Path: FEVER_FAST_PATH",
                    snippet=f"Verdict: {ground_truth_lookup['verdict']}",
                    url="fever://cache",
                    trust_score=ground_truth_lookup["confidence"]
                )
            ],
            expert_decisions=[],
            debate=None,
        )
    
    # ============================================================================
    # TIER 2: LLM REASONING (Threshold: 75%)
    # ============================================================================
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

    # Aggregate expert verdicts
    verdict, confidence = _aggregate(decisions, weights)
    tier_info["llm_confidence"] = confidence
    
    # Check if LLM reasoning is confident enough
    if confidence >= 0.75:
        # ✅ LLM is confident enough → STOP HERE (Tier 2 answer)
        tier_info["tier_used"] = "LLM_REASONING"
        tier_info["final_confidence"] = round(confidence, 2)
        tier_info["escalation_reason"] = None  # No escalation needed
        
        # Add cascade metadata to evidence
        cascade_evidence = evidence.copy()
        cascade_evidence.insert(0, EvidenceItem(
            source="Cascade Path: LLM_REASONING",
            title="Cascade Path: LLM_REASONING",
            snippet=f"LLM confidence: {confidence:.1%}",
            url="cascade://tier2",
            trust_score=confidence / 100.0  # Normalize from 0-100 to 0-1
        ))
        
        return FactCheckResponse(
            claim=claim,
            verdict=verdict,
            confidence=tier_info["final_confidence"],
            routed_experts=selected,
            expert_weights=weights,
            evidence=cascade_evidence,
            expert_decisions=decisions,
            debate=None,
        )
    
    # ============================================================================
    # TIER 3: FULL PIPELINE (Always Completes)
    # ============================================================================
    # LLM confidence < 75% → escalate to full verification + judge
    tier_info["tier_used"] = "FULL_PIPELINE"
    tier_info["escalation_reason"] = f"LLM confidence {tier_info['llm_confidence']:.0%} below threshold (75%)"
    
    # Run verification loop
    verification_info = await run_multi_agent_verification(claim, decisions, ground_truth_lookup)
    
    # Incorporate ground truth signal if available
    if ground_truth_lookup["status"] == "found" and ground_truth_lookup["confidence"] >= 0.85:
        gt_verdict = ground_truth_lookup["verdict"]
        if verification_info["consensus"]:
            # Experts align with ground truth
            verdict = gt_verdict
            confidence = min(ground_truth_lookup["confidence"] * 100, 95)
        else:
            # Experts disagree with ground truth
            if gt_verdict == "FALSE":
                verdict = "FALSE"
            confidence = max(confidence * 0.6, 20)
    
    # Check for expert disagreement and invoke judge if needed
    debate: DebateRound = None
    has_disagreement, pro_decision, con_decision = detect_disagreement(decisions)
    
    if has_disagreement:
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
    
    tier_info["final_confidence"] = round(confidence, 2)
    
    # Build evidence list with cascade metadata
    cascade_evidence = evidence.copy() if isinstance(evidence, list) else [evidence]
    cascade_info = EvidenceItem(
        source="Cascade Path: FULL_PIPELINE",
        title="Cascade Path: FULL_PIPELINE",
        snippet=f"FEVER: {tier_info['fever_confidence']:.0%} | LLM: {tier_info['llm_confidence']:.0%} → Escalated: {tier_info['escalation_reason']}",
        url="cascade://tier3",
        trust_score=0.9
    )
    
    return FactCheckResponse(
        claim=claim,
        verdict=verdict,
        confidence=tier_info["final_confidence"],
        routed_experts=selected,
        expert_weights=weights,
        evidence=[cascade_info] + cascade_evidence,
        expert_decisions=decisions,
        debate=debate,
    )
