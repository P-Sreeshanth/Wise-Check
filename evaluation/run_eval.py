import argparse
import asyncio
import json
import hashlib
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.pipeline import check_claim
from app.knowledge_base import FEVERDataset


LABELS = ["TRUE", "FALSE", "INSUFFICIENT_EVIDENCE", "PARTIALLY_TRUE"]


def _norm(label: str) -> str:
    label = label.strip().upper()
    if label in {"SUPPORTS", "TRUE"}:
        return "TRUE"
    if label in {"REFUTES", "FALSE"}:
        return "FALSE"
    if label in {"NOT ENOUGH INFO", "NEI", "INSUFFICIENT_EVIDENCE"}:
        return "INSUFFICIENT_EVIDENCE"
    return "PARTIALLY_TRUE"


async def evaluate(path: Path, limit: int) -> None:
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

    for row in rows:
        claim = row["claim"]
        gold = _norm(row["label"])
        pred = await check_claim(claim)
        pred_label = _norm(pred.verdict)
        is_correct = pred_label == gold
        correct += int(is_correct)
        if gold in confusion and pred_label in confusion[gold]:
            confusion[gold][pred_label] += 1
        outputs.append(
            {
                "claim": claim,
                "gold": gold,
                "pred": pred_label,
                "confidence": pred.confidence,
                "correct": is_correct,
            }
        )

    accuracy = (correct / total) if total else 0.0
    f1_scores = []
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[g][label] for g in LABELS if g != label)
        fn = sum(confusion[label][p] for p in LABELS if p != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        f1_scores.append(f1)
    macro_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0.0

    print(
        json.dumps(
            {
                "total": total,
                "correct": correct,
                "accuracy": round(accuracy, 4),
                "macro_f1": round(macro_f1, 4),
            },
            indent=2,
        )
    )

    out_file = path.parent / "eval_predictions.json"
    out_file.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    print(f"Saved predictions to: {out_file}")


def _fever_lookup_predict(fever: FEVERDataset, claim: str) -> str:
    verdict = fever.get_fact_verdict(claim)
    return verdict or "INSUFFICIENT_EVIDENCE"


async def evaluate_fast(path: Path, limit: int) -> None:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r.get("split") in {"paper_dev", "shared_task_dev"}]
    if not rows:
        all_rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = [r for r in all_rows if int(hashlib.md5(r["claim"].encode("utf-8")).hexdigest(), 16) % 5 == 0]
    if limit > 0:
        rows = rows[:limit]

    fever = FEVERDataset()
    total = len(rows)
    correct = 0
    for row in rows:
        gold = _norm(row["label"])
        pred = _fever_lookup_predict(fever, row["claim"])
        if pred == gold:
            correct += 1
    accuracy = (correct / total) if total else 0.0
    print(json.dumps({"mode": "fast", "total": total, "correct": correct, "accuracy": round(accuracy, 4)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=str, default="data/fever/fever_claims.jsonl", help="JSONL with keys: claim,label")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--mode", choices=["pipeline", "fast"], default="pipeline")
    args = parser.parse_args()
    if args.mode == "fast":
        asyncio.run(evaluate_fast(Path(args.data), args.limit))
    else:
        asyncio.run(evaluate(Path(args.data), args.limit))
