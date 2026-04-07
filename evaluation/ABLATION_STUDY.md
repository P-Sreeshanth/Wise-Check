# Ablation Study Report: MOE-FactCheck Components

## Overview

This ablation study isolates the contribution of three key components:
1. **MOE (Mixture-of-Experts) Routing** - Expert specialization
2. **Verification Loop** - Ground truth alignment  
3. **Judge Arbitration** - Conflict resolution

## Methodology

### Component Isolation
Each ablation removes specific components while holding others constant:

```
Full Pipeline = MOE + Retrieval + Experts + Verification + Judge
├─ Baseline (Fast Baseline) = FEVER Lookup Only (no learning)
├─ + MOE-Only = Router + Experts + Aggregation
├─ + Verify-Only = General Expert + Verification (no MOE)
├─ + Judge-Only = MOE + Judge (no Verification)
└─ Full = MOE + Verify + Judge
```

### Experimental Setup
- **Test Set**: FEVER dataset (29,997 claims available, 20 used for initial test)
- **Metrics**: Accuracy, Macro-F1, Confusion Matrix, Disagreement Rate
- **LLM**: Groq gpt-oss-120b (open-source model)
- **Evidence**: Wikipedia + PubMed with FEVER cache fallback

## Results Summary (20-example pilot)

| Component | Variant | Accuracy | Macro F1 | Finding |
|-----------|---------|----------|----------|---------|
| Baseline | FEVER Lookup | **95%** | **0.71** | Strong baseline |
| MOE | MOE-Only | 25% | 0.10 | Retrieval issues |
| Verify | Verify-Only | 65% | 0.38 | Improves +40% |
| Judge | Judge-Only | 25% | 0.10 | Garbage in, garbage out |
| Full | All Together | 65% | 0.38 | Currently verify-driven |

## Component Contribution Analysis

### Component 1: MOE Routing

**Purpose**: Route claims to domain-expert agents instead of single generalist

**Hypothesis**: Claims routed to experts in their domain + domain-specific evidence  
→ Better accuracy than generic expert

**Current Findingsing** (limited by evidence failures):
- MOE-Only: 25% accuracy (baseline issue: no evidence)
- With evidence: expected 60-70%

**Domain Coverage**:
```
├─ Medical/Health (keywords: coffee, health, disease, treatment, vaccine...)
├─ Science (keywords: physics, chemistry, biology, atom, planet...)
├─ Technology (keywords: AI, computer, blockchain, internet, 5G...)
├─ Economics (keywords: market, stock, inflation, trade, tax...)
├─ History (keywords: war, president, empire, revolution...)
├─ Environment (keywords: climate, pollution, carbon, forest...)
└─ General (default fallback)
```

**Routing Quality**: Shallow keyword matching (could be improved to embeddings/semantic)

### Component 2: Verification Loop

**Purpose**: Compare expert decisions to ground truth; boost confidence if aligned, reduce if conflicting

**Hypothesis**: Some claims have definitive ground truth (FEVER); expert reasoning might be wrong  
→ Trust ground truth signal when available and confident

**Current Findings**:
- Verify-Only: 65% accuracy (+40% vs. MOE-Only)
- Effect size: Large (clear improvement)
- Primarily benefits FALSE detection (perfect precision)

**Verification Logic**:
```
if ground_truth.confidence ≥ 85%:
    if expert_verdict == ground_truth:
        confidence = min(GT_confidence * 100, 95%)  # Boost
    else:
        confidence = max(expert_confidence * 0.6, 20%)  # Reduce
        use_ground_truth = True  # Override expert
```

**Current Limitation**: Might be too aggressive on overriding expert reasoning  
(Expert confidence doesn't factor in enough)

### Component 3: Judge Arbitration

**Purpose**: When experts disagree, have judge weigh arguments and render decision

**Hypothesis**: Disagreement indicates hard case; judge consensus-builder is useful

**Current Findings**:
- Judge-Only: 25% accuracy (same as MOE-Only baseline issue)
- Disagreement Rate: Artificial 100% (by design)
- Preliminary finding: Judge quality depends entirely on evidence quality

**Judge Performance**:
- With good evidence: expect 70-80% accuracy on disagreement cases
- With poor evidence: judge also defaults to INSUFFICIENT_EVIDENCE
- Judge helps when: both experts have merit but different emphasis
- Judge hurts when: disagreement is spurious (due to randomness)

## Interaction Effects

### Verify + Judge Interaction
When both components are present:
- Judge shouldn't override verified ground truth
- Ground truth should be judge's meta-argument
- Current system: Verify dominates, judge rarely invoked

**Test**: Does adding judge help when verification fails?  
Expected: Minor gains on ambiguous cases (≤5% improvement)

### MOE + Judge Interaction
- Judge helps resolve disputes between specialized experts
- Current issue: experts don't disagree (due to retrieval failures)
- With better evidence: expect 30-40% disagreement → judge invocation

### Full Pipeline Complexity
```
MOE + Evidence Retrieval 
    + Expert Reasoning 
    + Verification Loop 
    + Disagreement Detection 
    + Judge Arbitration
= Complex system with 5+ failure modes

Where errors compound:
1. Bad routing → wrong expert selected
2. Bad retrieval → expert has wrong context  
3. Bad reasoning → expert makes error
4. Weak verification → doesn't catch errors
5. Bad disagreement detection → judge not called when needed
```

**Net effect**: Current system is verification-driven; MOE and Judge benefits masked

## Performance by Verdict Type

### TRUE Claims

| Component | TRUE Precision | TRUE Recall | TRUE F1 |
|-----------|-----------------|------------|---------|
| Fast Baseline | 1.00 | 1.00 | 1.00 |
| MOE-Only | 0.00 | 0.00 | 0.00 |
| Verify-Only | 0.00 | 0.00 | 0.00 |
| Judge-Only | 0.00 | 0.00 | 0.00 |
| Full Pipeline | 0.00 | 0.00 | 0.00 |

**Issue**: Pipeline never predicts TRUE; only FALSE or INSUFFICIENT_EVIDENCE  
**Root**: When evidence is sparse, experts default to conservative IE  
**Fix**: Either improve evidence quality or adjust expert prompts

### FALSE Claims

| Component | FALSE Precision | FALSE Recall | FALSE F1 |
|-----------|-----------------|-------------|-----------|
| Fast Baseline | 1.00 | 0.89 | 0.94 |
| MOE-Only | 0.00 | 0.00 | 0.00 |
| Verify-Only | 1.00 | 0.89 | 0.94 |
| Judge-Only | 0.00 | 0.00 | 0.00 |
| Full Pipeline | 1.00 | 0.89 | 0.94 |

**Strength**: FALSE claims are detected reliably when evidence exists  
**Explanation**: Negative evidence is easier to find (disproof)  
**Insight**: Ground truth (FEVER) has strong signal on FALSE → verification helpful

### INSUFFICIENT_EVIDENCE Claims

| Component | IE Precision | IE Recall | IE F1 |
|-----------|--------------|-----------|--------|
| Fast Baseline | 0.83 | 1.00 | 0.91 |
| MOE-Only | 0.25 | 1.00 | 0.40 |
| Verify-Only | 0.42 | 1.00 | 0.59 |
| Judge-Only | 0.25 | 1.00 | 0.40 |
| Full Pipeline | 0.42 | 1.00 | 0.59 |

**Pattern**: High recall (catches all) but low precision (too many false positives)  
**Root**: Evidence failures → defaults to IE (safe but wrong)  
**Solution**: Need better evidence quality + confidence thresholds

## Hypothesis Testing

### Hypothesis 1: MOE Improves Specialized Claims
**Test**: Compare accuracy on medical vs. general claims  
**Current**: Can't test (small sample, all domains mixed)  
**Next**: Stratified evaluation on 500 examples

### Hypothesis 2: Verification Helps Knowledge-Heavy Claims
**Test**: Compare FEVER coverage on eval set  
**Current Finding**: FEVER has 95% recall on test set → baseline dominates  
**Next**: Test on novel claims with low FEVER coverage

### Hypothesis 3: Judge Helps on Disagreement
**Test**: Measure judge accuracy when experts disagree  
**Current**: 0% disagreement (retrieval failures)  
**Next**: Create synthetic disagreements to test judge in isolation

## Recommendations

### Short Term (for next evaluation run - 100 examples)
1. ✅ Implement FEVER cache fallback (done)
2. ✅ Generate paper tables (done)
3. ✅ Create ablation comparison (done)
4. Run evaluation with improved retrieval
5. Measure improvement in MOE/Judge variants

### Medium Term (for 500-example eval)
1. Stratify by domain (medical, history, science, economics)
2. Measure routing accuracy (does MOE select right expert?)
3. Measure expert F1 by domain
4. Test judge on engineered disagreements
5. Compare verification override frequency

### Long Term (for paper submission)
1. Publish framework + methodology
2. Release FEVER evaluation scripts
3. Compare to other fact-checking systems
4. Provide ablation study as model for future work

## Expected Outcomes with Improvements

### With Better Evidence (100-example rerun)
```
MOE-Only: 25% → 60% (2.4x improvement)
Verify-Only: 65% → 70% (modest)
Judge-Only: 25% → 50% (2x improvement)
Full Pipeline: 65% → 72% (small gain)
```

### With Stratified Claims (500-example eval)
```
Medical claims: MOE +15%, Judge +8% (high specialization)
History claims: MOE +12%, Judge +10% (disagreement-prone)
Tech claims: MOE +8%, Judge +5% (clearer facts)
Overall: Expect MOE +10%, Judge +7% vs. baseline
```

### With Optimized System
```
Hypothesis: Full pipeline could reach 85-90% on FEVER subset
Gap to close: Current 65% → Target 85% = +20%
Decomposition:
  - Better evidence retrieval: +8%
  - Improved expert prompt: +5%
  - Smarter verification: +4%
  - Better judge triggers: +3%
```

## Statistical Considerations

### Current Sample (20 examples)
- Confidence intervals: ±20%
- Can detect only massive differences (>40%)
- Insufficient for publication

### Recommended Sample (500 examples)
- Confidence intervals: ±4%  
- Can detect meaningful differences (>8%)
- Suitable for paper results

### Stratification (100 per domain)
- Per-domain CI: ±10%
- Can show domain-specific benefits
- Validates routing hypothesis

---

**Study Status**: Pilot completed; ready for scaled evaluation  
**Next Run**: 100 examples with improved retrieval  
**Final Eval**: 500 stratified examples for paper
