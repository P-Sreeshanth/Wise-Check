"""
Download and normalize FEVER dataset into data/fever/fever_claims.jsonl.

Usage:
  python scripts/download_fever.py
  python scripts/download_fever.py --splits train shared_task_dev
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx


SPLIT_URLS = {
    "train": [
        "https://fever.ai/download/fever/train.jsonl",
    ],
    "shared_task_dev": [
        "https://fever.ai/download/fever/shared_task_dev.jsonl",
    ],
    "paper_dev": [
        "https://fever.ai/download/fever/paper_dev.jsonl",
    ],
}


def download_text(urls: list[str], timeout_seconds: int = 120) -> str:
    last_error = None
    headers = {"User-Agent": "MOE-FactCheck/1.0 FEVER-Downloader"}
    for url in urls:
        try:
            with httpx.Client(timeout=timeout_seconds, headers=headers, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.text
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"Failed to download from all mirrors: {last_error}")


def parse_jsonl(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def normalize_row(raw: dict, split: str) -> dict | None:
    claim = (raw.get("claim") or "").strip()
    if not claim:
        return None

    label = raw.get("label", "NOT ENOUGH INFO")
    evidence = raw.get("evidence", [])
    if isinstance(evidence, list):
        evidence_text = f"FEVER evidence sets: {len(evidence)}"
    else:
        evidence_text = str(evidence)

    return {
        "id": raw.get("id", "unknown"),
        "claim": claim,
        "label": label,
        "split": split,
        "evidence": evidence_text,
        "evidence_sources": ["FEVER"],
        "keywords": [token for token in claim.lower().replace("-", " ").split() if len(token) > 2][:8],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download FEVER and convert to app format")
    parser.add_argument(
        "--splits",
        nargs="+",
        default=["shared_task_dev", "paper_dev"],
        choices=list(SPLIT_URLS.keys()),
        help="FEVER splits to download",
    )
    args = parser.parse_args()

    out_dir = Path("data/fever")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "fever_claims.jsonl"

    total_written = 0
    with out_file.open("w", encoding="utf-8") as writer:
        for split in args.splits:
            print(f"Downloading split: {split}")
            text = download_text(SPLIT_URLS[split])
            rows = parse_jsonl(text)
            split_written = 0
            for raw in rows:
                normalized = normalize_row(raw, split)
                if normalized is None:
                    continue
                writer.write(json.dumps(normalized, ensure_ascii=False) + "\n")
                split_written += 1
            total_written += split_written
            print(f"  wrote {split_written} rows")

    print(f"Done. Wrote {total_written} FEVER rows to {out_file}")


if __name__ == "__main__":
    main()
