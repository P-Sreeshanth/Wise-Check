"""
Multi-agent verification loop - uses LLM experts to verify claims against ground truth.
Creates explainability by showing how experts reason relative to established facts.
"""

from app.llm_client import LLMClient
from app.schemas import ExpertDecision
from app.knowledge_base import get_fact_store


VERIFIER_PROMPT = (
    "You are a verifier expert. Your job is to validate expert decisions against ground truth.\n"
    "Compare the expert's reasoning with the reference fact.\n"
    "Respond with JSON: {\"matches\": true/false, \"explanation\": \"...\", \"confidence\": 0-100}"
)


async def verify_against_ground_truth(
    claim: str,
    expert_decision: ExpertDecision,
    ground_truth_verdict: str,
    evidence_text: str
) -> dict:
    """
    Verify if expert's decision aligns with ground truth.
    
    Returns: {
        "matches": bool,
        "explanation": str,
        "confidence": float
    }
    """
    client = LLMClient()
    
    prompt = (
        f"Claim: {claim}\n\n"
        f"Evidence found: {evidence_text}\n\n"
        f"Ground Truth Verdict: {ground_truth_verdict}\n"
        f"Expert ({expert_decision.expert}) Verdict: {expert_decision.verdict}\n"
        f"Expert Reasoning: {expert_decision.rationale}\n\n"
        f"Does the expert's reasoning align with the ground truth? Explain why or why not.\n"
        f"Respond with JSON: {{\"matches\": true|false, \"explanation\": \"...\", \"confidence\": 0-100}}"
    )
    
    try:
        result = await client.reason(VERIFIER_PROMPT, prompt)
        return {
            "matches": result.get("matches", False),
            "explanation": result.get("explanation", ""),
            "confidence": float(result.get("confidence", 50))
        }
    except Exception as e:
        return {
            "matches": False,
            "explanation": f"Verification error: {str(e)}",
            "confidence": 0.0
        }


async def run_multi_agent_verification(
    claim: str,
    decisions: list[ExpertDecision],
    ground_truth_info: dict
) -> dict:
    """
    Run verification loop: Check if MOE experts align with ground truth.
    
    Returns: {
        "ground_truth_verdict": str,
        "ground_truth_source": str,
        "expert_alignment": dict,  # expert_name -> {matches, explanation, confidence}
        "consensus": bool,  # True if most experts align with ground truth
        "recommendation": str  # "Trust ground truth", "Trust experts", or "Inconclusive"
    }
    """
    fact_store = get_fact_store()
    
    if ground_truth_info["status"] != "found":
        return {
            "ground_truth_verdict": None,
            "ground_truth_source": "unknown",
            "expert_alignment": {},
            "consensus": None,
            "recommendation": "No ground truth found - rely on expert consensus"
        }
    
    gt_verdict = ground_truth_info["verdict"]
    gt_source = ground_truth_info["sources"][0] if ground_truth_info["sources"] else "unknown"
    evidence_text = ground_truth_info["evidence"]
    
    # Verify each expert against ground truth
    alignment_results = {}
    aligned_count = 0
    
    for decision in decisions:
        verification = await verify_against_ground_truth(
            claim=claim,
            expert_decision=decision,
            ground_truth_verdict=gt_verdict,
            evidence_text=evidence_text
        )
        
        alignment_results[decision.expert] = verification
        
        # Check if expert verdict matches ground truth
        if decision.verdict == gt_verdict or verification["matches"]:
            aligned_count += 1
    
    # Determine consensus
    total_experts = len(decisions)
    consensus_threshold = 0.5
    has_consensus = (aligned_count / total_experts) >= consensus_threshold if total_experts > 0 else False
    
    # Generate recommendation
    if has_consensus:
        recommendation = f"Strong alignment with ground truth ({aligned_count}/{total_experts} experts agree)"
    else:
        recommendation = f"Expert disagreement with ground truth. Recommend human review ({aligned_count}/{total_experts} experts align)"
    
    return {
        "ground_truth_verdict": gt_verdict,
        "ground_truth_source": gt_source,
        "expert_alignment": alignment_results,
        "consensus": has_consensus,
        "alignment_count": aligned_count,
        "total_experts": total_experts,
        "recommendation": recommendation
    }
