# From scientific papers to checked claim annotations

One private team project for 5 articles and 30 claims. This merges the unchanged Part 1 corpus and Participant 2's confirmed baseline/verification handoff. Retrieval, agent orchestration and a separate self-check were integrated here; team members must review and claim their own work. No human-only work or model runs were invented.

## Current files and provenance

- `data/papers/P01.json`–`P05.json` and `data/submission/inputs.jsonl`: unchanged 1,988-block corpus and 30 claims. `data/pdf/`, `data/text/`, `data/table_images/` and extraction scripts preserve verification and reproducibility.
- `data/partial/participant_02/`: 12 manual annotations, 12 actual baseline raw predictions and 12 human-corrected records. Original baseline traces: `logs/baseline_p2_qwen_bm25_v1/`. See `reports/contributions_participant2.md` and `reports/baseline_run_summary_p2.json`.
- `src/retrieval.py`: bilingual lexical/numeric ranking across every article block; `src/verification.py`: preliminary judgment; `src/self_check.py`: a separate model call that checks scientific content, source links and verdict; `src/agent.py`: bounded orchestration with one optional expanded search. Intermediate traces are saved separately in `logs/`.
- `src/baseline.py`: one-call baseline with its own fixed context policy. The baseline and agent can have different evidence budgets if the report explains the difference.

The seven team submission files (`manual`, `llm_raw`, `llm_corrected`, `agent_raw`, `agent_corrected`, `reviews`, `final_annotations`) are **not created** until genuine, complete records for all 30 claims exist. See `reports/current_completeness.json`. Missing outputs are missing experiments, not `insufficient` predictions.

## Install and validate

From the project directory, with Python 3.10+:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate_corpus.py
python scripts/validate_inputs.py
python scripts/validate.py --kind input --path data/submission/inputs.jsonl
python scripts/check_submission.py --allow-incomplete
```

## Run

Baseline, verification and agent require an OpenAI-compatible chat-completions server. Participant 2 used local Ollama with `qwen3:4b` configured via `configs/Modelfile.qwen3` as `qwen3-claims`. Start Ollama and set `LLM_BASE_URL=http://127.0.0.1:11434/v1`, `LLM_MODEL=qwen3-claims`, `LLM_API_KEY=ollama` (local placeholder). In PowerShell, use `$env:LLM_BASE_URL="http://127.0.0.1:11434/v1"` etc., and `$env:NO_PROXY="localhost,127.0.0.1,::1"`.

Preview without any model or saved prediction:

```bash
python run.py --method agent --input data/submission/inputs.jsonl --output outputs/preview.jsonl --instance-id claim_001 --top-k 8 --max-context-chars 12000 --dry-run
```

Inspect ranked candidates for P01; search logs include scores and exact source text:

```bash
python run.py --method retrieval --input data/submission/inputs.jsonl --output outputs/retrieval_candidates.jsonl --paper P01 --top-k 8 --max-context-chars 12000
```

Examples of new, real output paths (do not overwrite existing raw results):

```bash
python run.py --method agent --input data/submission/inputs.jsonl --output outputs/agent_raw_p01.jsonl --paper P01 --top-k 8 --max-context-chars 12000 --structured-output --reasoning-effort none --temperature 0 --max-output-tokens 1500 --timeout-seconds 1800 --logs-dir logs/agent_p01
python run.py --method baseline --input data/submission/inputs.jsonl --output outputs/llm_raw_p01.jsonl --paper P01 --context-strategy bm25 --top-k 8 --max-context-chars 12000 --structured-output --reasoning-effort none --temperature 0 --max-output-tokens 1500 --timeout-seconds 1800 --logs-dir logs/baseline_p01
```

`--instance-id` selects one claim. `--method verification --candidates <retrieval JSONL>` tests only the preliminary stage. `--method agent` runs all three stages. Invalid responses remain technical errors with traces; the program never converts them to `insufficient`. Record code/model versions, prompts, settings, context budgets and call counts. P05 is the holdout: freeze settings **before** its evaluation. Preserve the existing 12 baseline raw responses and their original configuration.

## Finish team annotation and scoring

1. Authors independently read their assigned source PDF and annotate their own claims before viewing model responses. Participant 1: 001, 002, 009, 010, 019, 020; Participant 2: 12 existing records; Participant 3: remaining 12.
2. Obtain raw baseline and agent responses for all 30 IDs. Check each answer against the PDF, recording every changed verdict/evidence link and measured `human_minutes` in method-specific corrected files. Never feed manual/corrected/final files to a model.
3. Give every claim another reviewer. Proposed allocation: P1 reviews P2's 003–006, 011–014 and P3's 007–008; P2 reviews P3's 015–018, 025–030; P3 reviews P1's six and P2's 021–024. Resolve disagreements and only then write `final_annotations`.
4. Merge real per-person files; this refuses duplicates, unknown IDs and missing claims:

```bash
python scripts/merge_partials.py --inputs data/partial/participant_01/manual.jsonl data/partial/participant_02/manual_p2.jsonl data/partial/participant_03/manual.jsonl --output data/submission/manual.jsonl
python scripts/check_submission.py --data-dir data/submission
```

The same merge script applies to other methods. Do not mix raw predictions with corrected annotations. Schemas are in `schemas/`; validation checks IDs against their articles.

Once independently agreed gold exists, score **raw** agent and baseline separately:

```bash
python scripts/score.py --inputs data/submission/inputs.jsonl --gold data/submission/final_annotations.jsonl --predictions data/submission/agent_raw.jsonl --corrected data/submission/agent_corrected.jsonl --output reports/agent_metrics.json
python scripts/score.py --inputs data/submission/inputs.jsonl --gold data/submission/final_annotations.jsonl --predictions data/submission/llm_raw.jsonl --corrected data/submission/llm_corrected.jsonl --output reports/baseline_metrics.json
```

Report evidence precision/recall, verdict accuracy and counts, correction counts, actual human time, at least three concrete errors covering search and verdict, and P05 separately. For robustness, prepare at least eight source claims and both independently checked meaning-preserving variants each; preserve original `bid`, use new variant IDs and a separate article path for formatting variants. Run the same frozen agent, then `python scripts/score_robustness.py --output reports/robustness_metrics.json`. Report two examined cases. This script cannot independently certify scientific equivalence of a paraphrase.

Source PDFs/images are included for private review; check distribution rights before publishing a repository. Never commit credentials. Extraction limits and attribution: `reports/preparation_report.md`, `ATTRIBUTION.md`.
