# Integration status — 10 December 2026

## Verified inputs

The four `data/papers/*.json` preserve their original article data and block IDs. Part 1 validation passes for all 4 papers, 107 pages, 1,762 blocks and 24 unique claims. The corresponding source PDFs, extracted text and table images are retained in this project. The existing 6 Participant 2 manual, raw baseline and human-corrected baseline records pass schema and actual article-bid checks. Existing 6 original baseline logs are retained untouched.

## Integrated executable code

The original baseline, verification, settings, schemas and scoring scripts are preserved. New `src/retrieval.py` searches every block of the relevant paper and ranks by Latin names, numeric terms and general Russian-to-English term aliases; its full API returns the original text, bid, score and provenance for each candidate and its verifier API returns IDs. It logs rankings, selected IDs and source text. `src/agent.py` passes candidates into Participant 2's `verify_claim` and invokes `src/self_check.py` as a separate model call. Self-check may revise verdict, evidence and rationale; one bounded expanded retrieval is allowed. All stages log raw intermediate decisions. The CLI supports `retrieval`, `baseline`, `verification` and `agent`; `--dry-run` makes no model calls. Output exists checks preserve experiments. Additional submission/robustness validation and merge utilities were added.

The code is a runnable integration prepared with AI assistance; Participant 3 has supplied no own code yet, so this must not be reported as their finished contribution. The retrieval author should inspect, run and explain its algorithm. Participant 3 should independently review and own any changes to self-check and orchestration. Initial lexical retrieval may miss evidence expressed only in different terminology or split across neighboring blocks; evidence quality still needs evaluation against independently agreed gold. Do not tune on P05, the selected holdout.

## Verification actually performed

- 20 synthetic/local-HTTP unit and integration tests passed; the added full-agent CLI test confirms two separate model calls, raw stage logs and a final six-field prediction. No scientific accuracy is inferred from synthetic responses.
- Original corpus and input validators passed; corpus source hashes agree with Part 1.
- Retrieval generated candidates and logs for 18 development claims on P01, P02 и P04 (`outputs/retrieval_candidates_dev.jsonl`, `logs/development/`), without model calls or claims of gold correctness. P05 was not used for development.
- No Ollama executable or model credentials are available in this workspace. The real agent and remaining baseline claims were **not** run here.

## Still needed for a compliant final submission

1. Collect participant manual annotations for the remaining claims.
2. Freeze model/version, code, prompts and evidence budgets before testing P05. The saved raw runs cover 18 additional baseline claims and all 24 agent claims. Preserve raw outputs/traces and document model cost/call counts.
3. Each author actually reviews both methods on own claims, records corrections and real minutes. Participant 2's baseline corrected records exist for six claims; their agent review is pending.
4. A different student independently reviews each of the 24, resolving conflicts by the source PDF, and creates `reviews.jsonl` and `final_annotations.jsonl` with true second-reviewer IDs.
5. After full gold exists, compute baseline/agent evidence and verdict metrics, analyze at least three concrete mistakes and P05 separately, document personal contributions and the full report.
6. Participant 3 creates and has a colleague confirm meaning-preserving paraphrase and formatting variants of at least eight source claims; run frozen agent and score with `scripts/score_robustness.py` and discuss at least two cases.

`reports/current_completeness.json` is intentionally `complete: false`. Files present only under `data/partial/` must not be presented as complete team JSONLs. Do not claim student-only verification was performed by generated code.

An additional six-record P01 AI-assisted evidence proposal is saved at `data/review_drafts/P01_ai_evidence_review.jsonl`. The author has confirmed checking it against the article and requested the six schema-valid pending records in `data/partial/participant_01/manual_p01.jsonl`; she reported 80 minutes total, split evenly across records. All six verdicts are warranted. The discussion of Figure 5(C) for claim_009 is on PDF page 7 and the figure itself is on page 8. The team report must preserve the AI-assisted origin of the initial proposal.
