import asyncio
import sys
sys.path.insert(0, 'c:\\Users\\HP\\Downloads\\Projec HAN')

from app.pipeline import check_claim

async def test():
    result = await check_claim("coffee helps in mood boost")
    print(f"Claim: {result.claim}")
    print(f"Verdict: {result.verdict}")
    print(f"Confidence: {result.confidence}%")
    print(f"\nExperts routed: {result.routed_experts}")
    print(f"Expert weights: {result.expert_weights}")
    print(f"\nNumber of expert decisions: {len(result.expert_decisions)}")
    for decision in result.expert_decisions:
        print(f"  - {decision.expert}: {decision.verdict} ({decision.confidence}%)")

asyncio.run(test())
