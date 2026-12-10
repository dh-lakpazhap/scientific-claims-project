# Scientific claim verification — team report (draft)

**Status:** Integration draft, not a finished scientific evaluation. Fill the marked sections only from real human checks, actual model runs and independently agreed labels.

## 1. Data

Four 2025 scientific papers (P01, P02, P04, P05) were converted from 107 PDF pages into 1,762 blocks: 1,643 text blocks, 43 table blocks and 76 captions. The corpus contains 24 genuine claims (six per paper) across numeric results, comparisons, ablations, generalization, efficiency, robustness and limitations. Bibliographic metadata are in `data/submission/paper_sources.jsonl`. Exact extraction approach, table checks, missing figure information, and PDF/version limitations are in `reports/preparation_report.md` and `reports/part1_report.docx`.

## 2. Three methods with the same claim/article input

Manual: authors must independently find evidence in the original article and record their own verdicts. Participant 2's six P02 records are supplied. P01 records are in the participant 1 partial file. P04/P05 manual drafts are in the participant 3 partial directory.

Six P01 suggestions in `data/review_drafts/P01_ai_evidence_review.jsonl` were AI-assisted source checks. Participant 1 has now confirmed checking the source and converted them into her pending annotation records; they are not independently agreed gold.

One-pass LLM: the frozen baseline chooses article context without any human labels, then makes one model call. Six original P02 outputs, model settings, traces and corrected results were provided by Participant 2. Its actual run report is `reports/report_participant2.md`. The other 18 raw outputs are in `outputs/llm_raw_remaining.jsonl`.

Agent: retrieval scans all available blocks of the correct article and ranks candidates. Verification sees selected original blocks and makes a preliminary verdict. A separate self-check sees the claim, original selected blocks and preliminary answer, verifies evidence and reasoning, and may revise it or request one expanded retrieval. Traces of each stage remain separate. This integration is tested with synthetic/local-HTTP fixtures; 24 raw agent predictions are in `outputs/agent_raw_all.jsonl`. Human corrections are pending.

## 3. Agent and responsibilities

See `reports/contributions.md` for verified ownership and missing work. The integration currently uses exact article IDs with bilingual/numeric lexical ranking, finite context budgets, validated JSON and original source text. Retrieval can fail on translated terminology or dispersed conditions. The verifier and self-check cannot cite an unsupplied `bid` and must surface technical failure instead of inventing an insufficient claim. The first implementation does not prove improved accuracy.

## 4. Independent review and gold

Pending: a second student independently checks each of the 24, resolving source disagreements before writing `final_annotations.jsonl`. Human minutes and reviewer identities must come from actual participants, not this draft.

## 5. Comparison and error analysis

Pending: score **raw** baseline and agent against the agreed final records by evidence precision/recall, verdict accuracy and class counts. Compare number of corrected evidence/labels and measured human minutes. Describe at least three cases with the claim, source blocks, both raw answers, correction and failure mechanism; include both retrieval and verdict errors. Show P05 held-out results separately and avoid population-level claims from 24 cases.

## 6. Robustness

Pending: freeze agent and gold, select at least eight source claims, independently approve equivalent paraphrases and neutral article-format variants, run the same agent on original and changed inputs, score verdict/evidence stability and accuracy, and explain two cases.

## 7. Conclusions and limitations

Pending until real model runs, human reviews and comparison are completed. Known extraction limitations: PDF formulas are text-only; figure curves cannot be reconstructed from their captions; selected P02 version has no external appendices; P04 Table S16 has columns outside the visible PDF.
