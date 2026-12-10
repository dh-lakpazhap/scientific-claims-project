# Robustness analysis — Participant 3

## Experimental setup

Model: Qwen3:4b (qwen3-claims, Ollama).
Hardware: Intel Arc 140T GPU.
Top-k: 8.
Temperature: 0.
Context budget: 12000 characters.
Source claims: 8.
Transformations: 16.
Runtime: 661.217 seconds.

## Preliminary stability metrics

Overall:
- Verdict stability: 9/16 (56.25%).
- Evidence set stability: 9/16 (56.25%).

Claim paraphrase:
- Verdict stability: 4/8 (50%).
- Evidence set stability: 3/8 (37.5%).

Article formatting:
- Verdict stability: 5/8 (62.5%).
- Evidence set stability: 6/8 (75%).

## Stable example: claim_017

Original, paraphrase and formatting variants
received warranted with confidence 0.95.
All three predictions selected block b086.
The numerical evidence directly supports the claim:
81.3 GB versus 44.4 GB, an 83% increase in VRAM.

## Unstable example: claim_016

Original: contradicted.
Paraphrase: overclaimed.
Article formatting: warranted.

The original and formatting variants selected
the same evidence set but produced different verdicts.
Neither retrieved the complete direct evidence
from blocks b125 and b128.
This indicates problems with evidence selection
and consistency of evidence interpretation.

## Conclusion

The agent was more sensitive to claim paraphrasing
than to article formatting in this experiment.
Self-check did not eliminate all reasoning errors.
High confidence did not guarantee correctness.

These are preliminary stability metrics.
Independent equivalence approval and agreed final
annotations are required for final accuracy metrics.
