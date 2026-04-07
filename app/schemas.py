from typing import Literal, Optional

from pydantic import BaseModel, Field


VerdictLabel = Literal["TRUE", "FALSE", "PARTIALLY_TRUE", "INSUFFICIENT_EVIDENCE"]
ExpertName = Literal[
    "medical",
    "science",
    "technology",
    "economics",
    "history",
    "environment",
    "general"
]


class FactCheckRequest(BaseModel):
    claim: str = Field(min_length=3, max_length=1000)


class EvidenceItem(BaseModel):
    source: str
    title: str
    snippet: str
    url: str
    trust_score: float = Field(ge=0, le=1.0, default=0.5)  # Trust weight for source


class ExpertDecision(BaseModel):
    expert: ExpertName
    verdict: VerdictLabel
    confidence: float = Field(ge=0, le=100)
    rationale: str


class DebateRound(BaseModel):
    """Record of expert debate on a claim"""
    pro_verdict: VerdictLabel
    pro_expert: ExpertName
    pro_rationale: str
    con_verdict: VerdictLabel
    con_expert: ExpertName
    con_rationale: str
    judge_verdict: VerdictLabel
    judge_confidence: float
    judge_rationale: str


class FactCheckResponse(BaseModel):
    claim: str
    verdict: VerdictLabel
    confidence: float = Field(ge=0, le=100)
    routed_experts: list[ExpertName]
    expert_weights: dict[ExpertName, float]
    evidence: list[EvidenceItem]
    expert_decisions: list[ExpertDecision]
    debate: Optional[DebateRound] = None  # Debate info if experts disagreed
