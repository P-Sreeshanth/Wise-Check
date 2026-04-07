"""
Confidence Thresholds Configuration
Tunable parameters for cascading pipeline behavior.
"""

# Tier 1: FEVER Fast-Path
# If FEVER lookup confidence >= FEVER_THRESHOLD, return immediately (no LLM)
TIER1_FEVER_THRESHOLD = 0.85

# Tier 2: LLM Reasoning  
# If aggregated expert confidence >= LLM_THRESHOLD, return (no judge needed)
TIER2_LLM_THRESHOLD = 0.75

# Tier 3: Full Pipeline
# Always completes if tiers 1-2 confidence below thresholds

# Cost estimates (in arbitrary units for cost-benefit analysis)
COST_FEVER = 0.001      # Instant lookup (negligible)
COST_LLM = 0.01         # Single LLM call + evidence retrieval
COST_JUDGE = 0.02       # Full MOE + judge (most expensive)

# Response time targets (in seconds, for monitoring)
TARGET_RESPONSE_TIME_TIER1 = 0.1   # 100ms (FEVER)
TARGET_RESPONSE_TIME_TIER2 = 30.0  # 30s (LLM reasoning)
TARGET_RESPONSE_TIME_TIER3 = 60.0  # 60s (full pipeline)

# Escalation logging
ENABLE_ESCALATION_LOGGING = True
ESCALATION_LOG_FILE = "evaluation/escalation_log.json"
