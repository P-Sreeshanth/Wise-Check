"""
Comprehensive evaluation suite for MOE-FactCheck paper.
Compares: Full Pipeline vs. Fast Baseline vs. Ablations (MOE-only, Verify-only, Judge-only)
Generates: Accuracy, F1, Confusion matrices, Disagreement analysis
Exports: Results for paper tables and figures
"""

import argparse
import asyncio
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.schemas import FactCheckResponse, ExpertDecision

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


def _compute_metrics(confusion: Dict[str, Dict[str, int]]) -> Dict:
    """Compute precision, recall, F1 for each label and macro average."""
    f1_scores = []
    per_label_metrics = {}
    
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[g][label] for g in LABELS if g != label)
        fn = sum(confusion[label][p] for p in LABELS if p != label)
        
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        
        f1_scores.append(f1)
        per_label_metrics[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }
    
    macro_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0.0
    return {
        "per_label": per_label_metrics,
        "macro_f1": round(macro_f1, 4),
    }


async def evaluate_pipeline(
    path: Path, 
    limit: int,
    pipeline_module_name: str,
    mode_name: str
) -> Tuple[Dict, List[Dict]]:
    """
    Evaluate any pipeline variant.
    
    Args:
        path: FEVER JSONL file
        limit: Max examples (-1 for all)
        pipeline_module_name: e.g., "app.pipeline" or "app.pipeline_ablation_moe_only"
        mode_name: e.g., "Full Pipeline", "MOE-Only"
    
    Returns:
        (metrics_dict, predictions_list)
    """
    # Dynamic import
    if "." in pipeline_module_name:
        module = __import__(pipeline_module_name, fromlist=["check_claim"])
        check_claim = module.check_claim
    else:
        from app.pipeline import check_claim
    
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r.get("split") in {"paper_dev", "shared_task_dev"}]
    if not rows:
        # Fallback: use hash-based sampling
        all_rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = [r for r in all_rows if int(hashlib.md5(r["claim"].encode("utf-8")).hexdigest(), 16) % 5 == 0]
    
    if limit > 0:
        rows = rows[:limit]
    
    total = len(rows)
    correct = 0
    outputs = []
    confusion = {g: {p: 0 for p in LABELS} for g in LABELS}
    disagreements = []
    
    print(f"\n{'='*60}")
    print(f"Evaluating: {mode_name} ({len(rows)} examples)")
    print(f"{'='*60}")
    
    for idx, row in enumerate(rows, 1):
        if idx % 10 == 0:
            print(f"  [{idx}/{total}] Processing...")
        
        claim = row["claim"]
        gold = _norm(row["label"])
        
        try:
            pred = await check_claim(claim)
            pred_label = _norm(pred.verdict)
        except Exception as e:
            print(f"    Error on claim {idx}: {e}")
            pred_label = "INSUFFICIENT_EVIDENCE"
            pred = None
        
        is_correct = pred_label == gold
        correct += int(is_correct)
        
        if gold in confusion and pred_label in confusion[gold]:
            confusion[gold][pred_label] += 1
        
        output_dict = {
            "claim": claim,
            "gold": gold,
            "pred": pred_label,
            "correct": is_correct,
        }
        
        if pred:
            output_dict["confidence"] = round(pred.confidence, 2)
            output_dict["routed_experts"] = pred.routed_experts
            output_dict["expert_count"] = len(pred.expert_decisions)
            output_dict["has_debate"] = pred.debate is not None
            
            # Track disagreement cases (experts don't agree)
            if pred.expert_decisions:
                expert_verdicts = [d.verdict for d in pred.expert_decisions]
                unique_verdicts = set(expert_verdicts)
                if len(unique_verdicts) > 1 or pred.debate:
                    disagreements.append({
                        "claim": claim,
                        "gold": gold,
                        "pred": pred_label,
                        "correct": is_correct,
                        "expert_verdicts": expert_verdicts,
                        "debate": pred.debate.dict() if pred.debate else None,
                    })
        
        outputs.append(output_dict)
    
    accuracy = (correct / total) if total else 0.0
    metrics = _compute_metrics(confusion)
    
    result = {
        "mode": mode_name,
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 4),
        "confusion_matrix": confusion,
        "metrics": metrics,
        "disagreement_count": len(disagreements),
        "disagreement_rate": round(len(disagreements) / total, 4) if total else 0.0,
    }
    
    print(f"  Accuracy: {result['accuracy']}")
    print(f"  Macro F1:  {metrics['macro_f1']}")
    print(f"  Disagreements: {result['disagreement_count']}/{total} ({result['disagreement_rate']*100:.1f}%)")
    
    return result, outputs, disagreements


async def evaluate_fast_baseline(path: Path, limit: int) -> Tuple[Dict, List[Dict]]:
    """Evaluate fast baseline: just FEVER lookup."""
    from app.knowledge_base import get_fact_store
    
    fact_store = get_fact_store()
    
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r.get("split") in {"paper_dev", "shared_task_dev"}]
    if not rows:
        all_rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = [r for r in all_rows if int(hashlib.md5(r["claim"].encode("utf-8")).hexdigest(), 16) % 5 == 0]
    
    if limit > 0:
        rows = rows[:limit]
    
    total = len(rows)
    correct = 0
    outputs = []
    confusion = {g: {p: 0 for p in LABELS} for g in LABELS}
    
    print(f"\n{'='*60}")
    print(f"Evaluating: Fast Baseline (FEVER Lookup) ({len(rows)} examples)")
    print(f"{'='*60}")
    
    for idx, row in enumerate(rows, 1):
        if idx % 50 == 0:
            print(f"  [{idx}/{total}] Processing...")
        
        claim = row["claim"]
        gold = _norm(row["label"])
        
        try:
            gt_lookup = await fact_store.lookup_fact(claim)
            if gt_lookup["status"] == "found":
                pred_label = _norm(gt_lookup["verdict"])
            else:
                pred_label = "INSUFFICIENT_EVIDENCE"
        except:
            pred_label = "INSUFFICIENT_EVIDENCE"
        
        is_correct = pred_label == gold
        correct += int(is_correct)
        
        if gold in confusion and pred_label in confusion[gold]:
            confusion[gold][pred_label] += 1
        
        outputs.append({
            "claim": claim,
            "gold": gold,
            "pred": pred_label,
            "correct": is_correct,
        })
    
    accuracy = (correct / total) if total else 0.0
    metrics = _compute_metrics(confusion)
    
    result = {
        "mode": "Fast Baseline (FEVER Lookup)",
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 4),
        "confusion_matrix": confusion,
        "metrics": metrics,
    }
    
    print(f"  Accuracy: {result['accuracy']}")
    print(f"  Macro F1:  {metrics['macro_f1']}")
    
    return result, outputs


async def run_comparison_eval(data_path: Path, limit: int, output_dir: Path):
    """Run all pipelines and export results."""
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    results = {}
    all_predictions = {}
    all_disagreements = {}
    
    # 1. Fast baseline
    fast_result, fast_preds = await evaluate_fast_baseline(data_path, limit)
    results["fast_baseline"] = fast_result
    all_predictions["fast_baseline"] = fast_preds
    
    # 2. MOE-only
    moe_result, moe_preds, moe_disagree = await evaluate_pipeline(
        data_path, limit, "app.pipeline_ablation_moe_only", "MOE-Only"
    )
    results["moe_only"] = moe_result
    all_predictions["moe_only"] = moe_preds
    all_disagreements["moe_only"] = moe_disagree
    
    # 3. Verification-only
    verify_result, verify_preds, verify_disagree = await evaluate_pipeline(
        data_path, limit, "app.pipeline_ablation_verify_only", "Verify-Only"
    )
    results["verify_only"] = verify_result
    all_predictions["verify_only"] = verify_preds
    all_disagreements["verify_only"] = verify_disagree
    
    # 4. Judge-only
    judge_result, judge_preds, judge_disagree = await evaluate_pipeline(
        data_path, limit, "app.pipeline_ablation_judge_only", "Judge-Only"
    )
    results["judge_only"] = judge_result
    all_predictions["judge_only"] = judge_preds
    all_disagreements["judge_only"] = judge_disagree
    
    # 5. Full pipeline
    full_result, full_preds, full_disagree = await evaluate_pipeline(
        data_path, limit, "app.pipeline", "Full Pipeline"
    )
    results["full_pipeline"] = full_result
    all_predictions["full_pipeline"] = full_preds
    all_disagreements["full_pipeline"] = full_disagree
    
    # Export summary
    summary = {
        "test_set_size": limit if limit > 0 else "all",
        "variants": {
            name: {
                "accuracy": r["accuracy"],
                "macro_f1": r["metrics"]["macro_f1"],
                "disagreement_rate": r.get("disagreement_rate", None),
            }
            for name, r in results.items()
        },
        "full_results": results,
    }
    
    summary_file = output_dir / "evaluation_summary.json"
    summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n✓ Saved summary: {summary_file}")
    
    # Export per-prediction results
    for variant, preds in all_predictions.items():
        pred_file = output_dir / f"{variant}_predictions.json"
        pred_file.write_text(json.dumps(preds, indent=2), encoding="utf-8")
    print(f"✓ Saved predictions for all variants")
    
    # Export disagreement analysis
    for variant, disagree in all_disagreements.items():
        disagree_file = output_dir / f"{variant}_disagreements.json"
        disagree_file.write_text(json.dumps(disagree, indent=2), encoding="utf-8")
    print(f"✓ Saved disagreement analysis for ablations")
    
    # Export confusion matrices and F1 scores as CSV for paper tables
    tables_file = output_dir / "paper_tables.txt"
    with open(tables_file, "w") as f:
        f.write("="*80 + "\n")
        f.write("PAPER TABLE 1: ACCURACY & MACRO-F1 COMPARISON\n")
        f.write("="*80 + "\n\n")
        
        f.write("| Variant | Accuracy | Macro-F1 | Disagreement Rate |\n")
        f.write("|---------|----------|----------|-------------------|\n")
        
        for name in ["fast_baseline", "moe_only", "verify_only", "judge_only", "full_pipeline"]:
            r = results[name]
            disagree_pct = f"{r.get('disagreement_rate', 0)*100:.1f}%" if "disagreement_rate" in r else "N/A"
            f.write(f"| {r['mode']:30} | {r['accuracy']:.4f} | {r['metrics']['macro_f1']:.4f} | {disagree_pct:>16} |\n")
        
        f.write("\n" + "="*80 + "\n")
        f.write("PAPER TABLE 2: CONFUSION MATRICES (FULL PIPELINE)\n")
        f.write("="*80 + "\n\n")
        
        full_confusion = results["full_pipeline"]["confusion_matrix"]
        f.write("Predicted\\Actual | TRUE | FALSE | IE | PT |\n")
        f.write("|---|---|---|---|---|\n")
        for true_label in LABELS:
            f.write(f"| {true_label:15} |")
            for pred_label in LABELS:
                count = full_confusion.get(true_label, {}).get(pred_label, 0)
                f.write(f" {count:3} |")
            f.write("\n")
        
        f.write("\n" + "="*80 + "\n")
        f.write("PAPER TABLE 3: PER-LABEL METRICS (FULL PIPELINE)\n")
        f.write("="*80 + "\n\n")
        
        f.write("| Label | Precision | Recall | F1 |\n")
        f.write("|-------|-----------|--------|----|\n")
        
        per_label = results["full_pipeline"]["metrics"]["per_label"]
        for label in LABELS:
            m = per_label[label]
            f.write(f"| {label:20} | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} |\n")
    
    print(f"✓ Saved paper tables: {tables_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("EVALUATION COMPLETE - SUMMARY")
    print("="*80)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=str, default="data/fever/fever_claims.jsonl")
    parser.add_argument("--limit", type=int, default=100, help="Max examples to evaluate (-1 for all)")
    parser.add_argument("--output", type=str, default="evaluation/results", help="Output directory for results")
    args = parser.parse_args()
    
    asyncio.run(run_comparison_eval(
        Path(args.data),
        args.limit,
        Path(args.output)
    ))
