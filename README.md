# MOE-FactCheck (Paper Project)

## What this project does (simple)
This is an AI fact-checking system.
Instead of using one model, we use multiple expert agents.

For each claim, the system:
1. Routes the claim to relevant experts
2. Retrieves evidence
3. Gets expert verdicts
4. Verifies against known facts (FEVER/KB)
5. Uses a judge if experts disagree
6. Returns final verdict + confidence + explanation

Goal: make fact-checking more reliable and more explainable.

---

## Why we are building this (for paper)
We are preparing a research paper on multi-agent fact verification.

### Main research question
Can a Mixture-of-Experts pipeline with a verification loop improve accuracy and trust over a single-model baseline?

### Paper plan
- Evaluate on FEVER claims
- Compare fast baseline vs full pipeline
- Report Accuracy / F1
- Analyze disagreement cases
- Show when ground truth should override experts

---

## Novelty (very simple)
Our novelty is the **combination** of 3 ideas:

1. **Expert routing (MOE):** send each claim to the most relevant experts.
2. **Verification loop:** compare expert outputs to trusted facts when available.
3. **Judge on conflict:** when experts disagree, a judge agent resolves the final decision.

In one sentence:
> We combine specialization + fact alignment + conflict resolution in one practical pipeline.

---

## Architecture diagram
```mermaid
flowchart TD
	A[Input Claim] --> B[Expert Router]
	B --> C[Evidence Retrieval]
	C --> D1[Expert 1]
	C --> D2[Expert 2]
	C --> D3[Expert 3]
	D1 --> E[Aggregate Expert Decisions]
	D2 --> E
	D3 --> E
	F[Ground Truth Lookup\nFEVER/Knowledge Base] --> G[Verification Loop]
	E --> G
	G --> H{Experts disagree?}
	H -- Yes --> I[Judge Agent]
	H -- No --> J[Final Verdict]
	I --> J
	J --> K[Confidence + Rationale]
```

---

## Example (one claim)
**Claim:** "The Eiffel Tower is in Berlin."

1. Router selects geography/history experts.
2. Retriever finds evidence about Eiffel Tower location.
3. Experts mostly output `FALSE` with high confidence.
4. Ground-truth lookup says `FALSE`.
5. Verification loop confirms alignment.
6. Final output: `FALSE`, high confidence, with explanation.

If experts had disagreed, the judge would choose the final verdict.

---

## Quick run
### Backend
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:5173

### Download FEVER data
```bash
python scripts/download_fever.py
```

---

## Evaluation
```bash
python evaluation/run_eval.py --mode pipeline --limit 200
python evaluation/run_eval.py --mode fast --limit 2000
```

---

## Current status
- Core pipeline works
- FEVER integration works
- Evaluation script exists
- Ready for paper experiments
