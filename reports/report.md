# Scientific claim verification — team report (draft)

**Status:** Integration draft, not a finished scientific evaluation. Fill the marked sections only from real human checks, actual model runs and independently agreed labels.

## 1. Data

Five 2025 scientific papers (P01–P05) were converted from 128 PDF pages into 1,988 blocks: 1,837 text blocks, 57 table blocks and 94 captions. The corpus contains 30 genuine claims (six per paper) across numeric results, comparisons, ablations, generalization, efficiency, robustness and limitations. Bibliographic metadata are in `data/submission/paper_sources.jsonl`. Exact extraction approach, table checks, missing figure information, and PDF/version limitations are in `reports/preparation_report.md` and `reports/part1_report.docx`.

## 2. Three methods with the same claim/article input

Manual: authors find evidence themselves in the original article and record their own verdicts. Currently only Participant 2's twelve P02/P03 records are supplied; P01 and P04/P05 are pending.

One-pass LLM: the frozen baseline chooses article context without any human labels, then makes one model call. Twelve original P02/P03 outputs, model settings, traces and corrected results were provided by Participant 2. Its actual run report is `reports/report_participant2.md`. The other 18 outputs are pending.

Agent: retrieval scans all available blocks of the correct article and ranks candidates. Verification sees selected original blocks and makes a preliminary verdict. A separate self-check sees the claim, original selected blocks and preliminary answer, verifies evidence and reasoning, and may revise it or request one expanded retrieval. Traces of each stage remain separate. This integration is tested with synthetic/local-HTTP fixtures; real agent predictions and human corrections are pending.

## 3. Agent and responsibilities

See `reports/contributions.md` for verified ownership and missing work. The integration currently uses exact article IDs with bilingual/numeric lexical ranking, finite context budgets, validated JSON and original source text. Retrieval can fail on translated terminology or dispersed conditions. The verifier and self-check cannot cite an unsupplied `bid` and must surface technical failure instead of inventing an insufficient claim. The first implementation does not prove improved accuracy.

## 4. Independent review and gold

Pending: a second student independently checks each of the 30, resolving source disagreements before writing `final_annotations.jsonl`. Human minutes and reviewer identities must come from actual participants, not this draft.

## 5. Comparison and error analysis

Pending: score **raw** baseline and agent against the agreed final records by evidence precision/recall, verdict accuracy and class counts. Compare number of corrected evidence/labels and measured human minutes. Describe at least three cases with the claim, source blocks, both raw answers, correction and failure mechanism; include both retrieval and verdict errors. Show P05 held-out results separately and avoid population-level claims from 30 cases.

## 6. Robustness

Pending: freeze agent and gold, select at least eight source claims, independently approve equivalent paraphrases and neutral article-format variants, run the same agent on original and changed inputs, score verdict/evidence stability and accuracy, and explain two cases.

## 7. Conclusions and limitations

Pending until real model runs, human reviews and comparison are completed. Known extraction limitations: PDF formulas are text-only; figure curves cannot be reconstructed from their captions; selected P02 version has no external appendices; P04 Table S16 has columns outside the visible PDF.
