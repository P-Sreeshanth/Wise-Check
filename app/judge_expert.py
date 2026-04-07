"""
Judge expert for resolving expert disagreements.
Uses debate reasoning to arrive at final verdict.
"""

from app.llm_client import LLMClient
from app.schemas import ExpertDecision, VerdictLabel, EvidenceItem, DebateRound


JUDGE_SYSTEM_PROMPT = (
    "You are a neutral fact-checking judge. Your role is to evaluate expert disagreements "
    "and determine the most likely verdict based on evidence quality and expert reasoning. "
    "Be concise but thorough. Always respond with ONLY a JSON object containing: "
    "{\"verdict\": \"TRUE|FALSE|PARTIALLY_TRUE|INSUFFICIENT_EVIDENCE\", \"confidence\": 0-100, \"rationale\": \"...\"}"
)


async def judge_expert_debate(
    claim: str,
    pro_decision: ExpertDecision,
    con_decision: ExpertDecision,
    evidence: list[EvidenceItem]
) -> dict:
    """
    Judge expert evaluates conflicting expert opinions.
    
    Returns a decision tuple with verdict and rationale.
    """
    client = LLMClient()
    
    evidence_text = "\n".join([
        f"- [{e.source}] {e.title}: {e.snippet}"
        for e in evidence[:5]  # Top 5 evidence items
    ])
    
    prompt = (
        f"You are resolving a fact-checking disagreement.\n\n"
        f"Claim: {claim}\n\n"
        f"Evidence:\n{evidence_text}\n\n"
        f"Expert {pro_decision.expert.upper()} says:\n"
        f"Verdict: {pro_decision.verdict}\n"
        f"Confidence: {pro_decision.confidence}%\n"
        f"Reasoning: {pro_decision.rationale}\n\n"
        f"Expert {con_decision.expert.upper()} says:\n"
        f"Verdict: {con_decision.verdict}\n"
        f"Confidence: {con_decision.confidence}%\n"
        f"Reasoning: {con_decision.rationale}\n\n"
        f"Evaluate the evidence and reasoning. Which expert's verdict is better supported?\n"
        f"Respond with JSON: {{\"verdict\": \"TRUE|FALSE|PARTIALLY_TRUE|INSUFFICIENT_EVIDENCE\", \"confidence\": 0-100, \"rationale\": \"...\"}}"
    )
    
    result = await client.reason(JUDGE_SYSTEM_PROMPT, prompt)
    
    return {
        "verdict": result["verdict"],
        "confidence": float(result["confidence"]),
        "rationale": result["rationale"]
    }


def detect_disagreement(decisions: list[ExpertDecision]) -> tuple[bool, ExpertDecision, ExpertDecision]:
    """
    Detect if experts have conflicting verdicts.
    
    Returns:
    - (True, pro_decision, con_decision) if there's disagreement
    - (False, None, None) if consensus
    """
    if len(decisions) < 2:
        return False, None, None
    
    # Group by verdict
    by_verdict = {}
    for d in decisions:
        if d.verdict not in by_verdict:
            by_verdict[d.verdict] = []
        by_verdict[d.verdict].append(d)
    
    # If only one verdict, no disagreement
    if len(by_verdict) == 1:
        return False, None, None
    
    # If split between multiple verdicts, trigger debate
    # Pick the most confident pro/con experts
    all_verdicts = list(by_verdict.keys())
    
    # Separate into supporting vs non-supporting
    supporting = []
    non_supporting = []
    
    for v, decs in by_verdict.items():
        if v in ["TRUE", "PARTIALLY_TRUE"]:
            supporting.extend(decs)
        else:
            non_supporting.extend(decs)
    
    if supporting and non_supporting:
        pro = max(supporting, key=lambda d: d.confidence)
        con = max(non_supporting, key=lambda d: d.confidence)
        return True, pro, con
    
    return False, None, None
