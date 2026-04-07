from collections import defaultdict

from app.experts import run_expert
from app.retrieval import retrieve_evidence
from app.router import route_claim, top_experts
from app.schemas import ExpertDecision, FactCheckResponse, VerdictLabel, EvidenceItem, DebateRound
from app.judge_expert import detect_disagreement, judge_expert_debate
from app.knowledge_base import get_fact_store
from app.verification_loop import run_multi_agent_verification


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
    Check claim with multi-agent verification loop:
    1. Check ground truth (FEVER)
    2. Route to MOE experts
    3. Verify expert alignment with ground truth
    4. Use both signals to determine final verdict
    """
    # Step 1: Check against ground truth (FEVER dataset + Wikidata)
    fact_store = get_fact_store()
    ground_truth_lookup = await fact_store.lookup_fact(claim)
    
    weights = route_claim(claim)
    selected = top_experts(weights, top_k=4)  # Get top 4 experts for multi-agent MOE

    try:
        evidence = await retrieve_evidence(claim, selected)
    except Exception as e:
        print(f"Retrieval error: {e}")
        evidence = [EvidenceItem(source="Error", title="Retrieval Failed", snippet=str(e), url="#")]

    # Step 2: Route to MOE experts (always run expert reasoning, don't skip)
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

    # Step 3: Run multi-agent verification loop
    verification_info = await run_multi_agent_verification(claim, decisions, ground_truth_lookup)
    
    # Step 4: Aggregate expert decisions
    verdict, confidence = _aggregate(decisions, weights)
    
    # Step 5: Incorporate ground truth signal
    if ground_truth_lookup["status"] == "found" and ground_truth_lookup["confidence"] >= 0.85:
        # Ground truth is very confident
        if verification_info["consensus"]:
            # Experts align with ground truth - high confidence
            verdict = ground_truth_lookup["verdict"]
            confidence = min(ground_truth_lookup["confidence"] * 100, 95)
        else:
            # Experts disagree with ground truth - lower expert confidence
            gt_verdict = ground_truth_lookup["verdict"]
            if verdict != gt_verdict:
                confidence = max(confidence * 0.6, 20)
                # Use ground truth verdict if it's FALSE (negative verdicts are more trustworthy)
                if gt_verdict == "FALSE":
                    verdict = "FALSE"
    
    # Step 6: Check if experts disagree and trigger debate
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
            
            # Use judge's verdict if there's clear disagreement
            verdict = judge_result["verdict"]
            confidence = judge_result["confidence"]
        except Exception as e:
            print(f"Judge error: {e}")
            # Fall back to aggregated verdict on judge failure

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
