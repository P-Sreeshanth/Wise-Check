"""
Evaluation script for Confidence-Cascading pipeline.
Measures: Response time, tier distribution, accuracy, compute cost savings.
"""

import argparse
import asyncio
import json
import hashlib
import time
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.pipeline_cascading import check_claim_cascading
from app.pipeline import check_claim as check_claim_full

LABELS = ["TRUE", "FALSE", "INSUFFICIENT_EVIDENCE", "PARTIALLY_TRUE"]


def _norm(label: str) -> str:
    """Normalize label to canonical form."""
    label = label.strip().upper()
    if label in {"SUPPORTS", "TRUE"}:
        return "TRUE"
    if label in {"REFUTES", "FALSE"}:
        return "FALSE"
    if label in {"NOT ENOUGH INFO", "NEI", "INSUFFICIENT_EVIDENCE"}:
        return "INSUFFICIENT_EVIDENCE"
    return "PARTIALLY_TRUE"


async def evaluate_cascading(data_path: Path, limit: int, output_dir: Path):
    """
    Evaluate cascading pipeline.
    Tracks: response time, tier distribution, accuracy, cost savings
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    rows = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r.get("split") in {"paper_dev", "shared_task_dev"}]
    if not rows:
        all_rows = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = [r for r in all_rows if int(hashlib.md5(r["claim"].encode("utf-8")).hexdigest(), 16) % 5 == 0]
    
    if limit > 0:
        rows = rows[:limit]
    
    total = len(rows)
    correct = 0
    outputs = []
    
    # Metrics
    tier_distribution = defaultdict(int)
    response_times = {"fever": [], "llm": [], "full": []}
    cost_estimates = []  # In arbitrary units
    
    print(f"\n{'='*70}")
    print(f"Evaluating: Confidence-Cascading Pipeline ({total} examples)")
    print(f"{'='*70}")
    
    for idx, row in enumerate(rows, 1):
        if idx % 10 == 0:
            print(f"  [{idx}/{total}] Processing...")
        
        claim = row["claim"]
        gold = _norm(row["label"])
        
        try:
            # Time the cascading pipeline
            start_time = time.time()
            pred = await check_claim_cascading(claim)
            elapsed = time.time() - start_time
            
            pred_label = _norm(pred.verdict)
        except Exception as e:
            print(f"    Error on claim {idx}: {e}")
            pred_label = "INSUFFICIENT_EVIDENCE"
            pred = None
            elapsed = 0
        
        is_correct = pred_label == gold
        correct += int(is_correct)
        
        # Extract tier info from evidence
        tier_used = "unknown"
        if pred and pred.evidence:
            cascade_info = [e for e in pred.evidence if "Cascade" in e.source]
            if cascade_info:
                # Parse tier from title like "Cascade Path: FEVER_FAST_PATH"
                title = cascade_info[0].title
                if "FEVER_FAST_PATH" in title:
                    tier_used = "tier_1_fever"
                    response_times["fever"].append(elapsed)
                    cost_estimates.append(0.001)  # Minimal cost
                elif "LLM_REASONING" in title:
                    tier_used = "tier_2_llm"
                    response_times["llm"].append(elapsed)
                    cost_estimates.append(0.01)  # LLM cost
                elif "FULL_PIPELINE" in title:
                    tier_used = "tier_3_full"
                    response_times["full"].append(elapsed)
                    cost_estimates.append(0.02)  # Full pipeline cost
        
        tier_distribution[tier_used] += 1
        
        output_dict = {
            "claim": claim,
            "gold": gold,
            "pred": pred_label,
            "correct": is_correct,
            "response_time_sec": round(elapsed, 2),
            "tier_used": tier_used,
        }
        
        if pred:
            output_dict["confidence"] = round(pred.confidence, 2)
        
        outputs.append(output_dict)
    
    accuracy = (correct / total) if total else 0.0
    
    # Calculate statistics
    stats = {
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 4),
        "tier_distribution": dict(tier_distribution),
        "tier_percentages": {
            k: f"{v/total*100:.1f}%" for k, v in tier_distribution.items()
        },
        "response_time_stats": {
            "tier_1_fever_avg": round(sum(response_times["fever"]) / len(response_times["fever"]), 3) if response_times["fever"] else 0,
            "tier_2_llm_avg": round(sum(response_times["llm"]) / len(response_times["llm"]), 3) if response_times["llm"] else 0,
            "tier_3_full_avg": round(sum(response_times["full"]) / len(response_times["full"]), 3) if response_times["full"] else 0,
            "overall_avg": round(sum(response_times["fever"] + response_times["llm"] + response_times["full"]) / total, 3) if total > 0 else 0,
        },
        "estimated_cost": {
            "total_units": round(sum(cost_estimates), 2),
            "per_claim_avg": round(sum(cost_estimates) / total, 4) if total else 0,
            "vs_always_full": "1.0x baseline" if sum(cost_estimates) == 0.02 * total else f"{sum(cost_estimates) / (0.02 * total):.2f}x baseline",
        }
    }
    
    # Print summary
    print(f"\n{'='*70}")
    print(f"CASCADING PIPELINE RESULTS")
    print(f"{'='*70}")
    print(f"Overall Accuracy: {stats['accuracy']:.1%}")
    print(f"Average Response Time: {stats['response_time_stats']['overall_avg']:.3f}s")
    print(f"\nTier Distribution:")
    for tier, count in sorted(tier_distribution.items()):
        pct = count / total * 100
        print(f"  {tier}: {count:3d} ({pct:5.1f}%)")
    print(f"\nAverage Response Times by Tier:")
    for key, val in stats['response_time_stats'].items():
        if 'avg' in key:
            print(f"  {key}: {val:.3f}s")
    print(f"\nEstimated Cost Savings:")
    print(f"  {stats['estimated_cost']['vs_always_full']}")
    print(f"  ({stats['estimated_cost']['per_claim_avg']:.4f} units/claim vs 0.02 baseline)")
    
    # Export results
    results_file = output_dir / "cascading_results.json"
    results_file.write_text(json.dumps({
        "stats": stats,
        "predictions": outputs
    }, indent=2), encoding="utf-8")
    
    predictions_file = output_dir / "cascading_predictions.json"
    predictions_file.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    
    # Create comparison summary
    summary_file = output_dir / "cascading_summary.txt"
    with open(summary_file, "w") as f:
        f.write("="*70 + "\n")
        f.write("CONFIDENCE-CASCADING PIPELINE - EVALUATION SUMMARY\n")
        f.write("="*70 + "\n\n")
        
        f.write(f"TEST SET SIZE: {total}\n")
        f.write(f"OVERALL ACCURACY: {stats['accuracy']:.1%}\n")
        f.write(f"AVERAGE RESPONSE TIME: {stats['response_time_stats']['overall_avg']:.3f} seconds\n\n")
        
        f.write("TIER DISTRIBUTION:\n")
        for tier, count in sorted(tier_distribution.items()):
            pct = count / total * 100
            f.write(f"  Tier 1 (FEVER Fast-Path): {tier_distribution.get('tier_1_fever', 0):3d} ({tier_distribution.get('tier_1_fever', 0)/total*100:5.1f}%)\n")
        
        f.write(f"\nEFFICIENCY GAINS:\n")
        f.write(f"  Cost Reduction: {stats['estimated_cost']['vs_always_full']}\n")
        f.write(f"  Estimated Savings: {(1 - sum(cost_estimates) / (0.02 * total)) * 100:.1f}% cost reduction\n")
        
        f.write(f"\nRESPONSE TIME BREAKDOWN:\n")
        f.write(f"  Tier 1 (FEVER): {stats['response_time_stats']['tier_1_fever_avg']:.3f}s\n")
        f.write(f"  Tier 2 (LLM): {stats['response_time_stats']['tier_2_llm_avg']:.3f}s\n")
        f.write(f"  Tier 3 (Full): {stats['response_time_stats']['tier_3_full_avg']:.3f}s\n")
    
    print(f"\n[OK] Results saved to: {output_dir}")
    print(f"  - {results_file.name}")
    print(f"  - {predictions_file.name}")
    print(f"  - {summary_file.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=str, default="data/fever/fever_claims.jsonl")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--output", type=str, default="evaluation/cascading_results")
    args = parser.parse_args()
    
    asyncio.run(evaluate_cascading(
        Path(args.data),
        args.limit,
        Path(args.output)
    ))
