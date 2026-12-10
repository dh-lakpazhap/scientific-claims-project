"""Run retrieval, one-pass baseline, preliminary verification, or the full agent."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from src.baseline import annotate_baseline
from src.llm_client import ChatClient, LLMSettings
from src.paper_loader import load_inputs, load_paper
from src.verification import verify_claim
from src.agent import annotate_agent
from src.retrieval import retrieve

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--method', required=True, choices=['baseline', 'retrieval', 'verification', 'agent'])
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--paper', nargs='+', help='Explicit subset, e.g. P02 P03; keep P05 held out during development')
    parser.add_argument('--instance-id', help='Run one exact claim, e.g. claim_003')
    parser.add_argument('--reasoning-effort', default=None, help='For Ollama Qwen3 use none; provider-specific')
    parser.add_argument('--candidates', help='JSONL: instance_id and candidate_bids, from retrieval')
    parser.add_argument('--logs-dir', default='logs')
    parser.add_argument('--context-strategy', choices=['full', 'bm25'], default='full')
    parser.add_argument('--max-context-chars', type=int, default=300000)
    parser.add_argument('--top-k', type=int, default=40)
    parser.add_argument('--temperature', type=float, default=None)
    parser.add_argument('--max-output-tokens', type=int, default=1500)
    parser.add_argument('--timeout-seconds', type=float, default=120)
    parser.add_argument('--structured-output', action='store_true', help='Enforce JSON Schema at a supporting provider (local Ollama)')
    parser.add_argument('--json-mode', action='store_true', help='Only if supported by your provider')
    parser.add_argument('--dry-run', action='store_true', help='Validate inputs and context; no LLM, no predictions')
    args = parser.parse_args()
    root = args.root.resolve()
    def local(value):
        p = Path(value)
        return p if p.is_absolute() else root / p
    all_inputs = load_inputs(local(args.input))
    inputs = [r for r in all_inputs if (not args.paper or r['paper_id'] in args.paper) and (not args.instance_id or r['instance_id'] == args.instance_id)]
    if not inputs:
        parser.error('No inputs selected')
    if args.paper and set(args.paper) - {r['paper_id'] for r in all_inputs}:
        parser.error('Unknown paper in --paper')
    if args.max_context_chars <= 0 or args.top_k <= 0:
        parser.error('Context budget and top_k must be positive')
    candidates = {}
    if args.method == 'verification':
        if not args.candidates:
            parser.error('verification requires --candidates; it does not replace the complete agent')
        for line in local(args.candidates).read_text(encoding='utf-8-sig').splitlines():
            record = json.loads(line)
            if set(record) != {'instance_id', 'candidate_bids'} or record['instance_id'] in candidates:
                parser.error('Invalid or duplicate candidate record')
            candidates[record['instance_id']] = record['candidate_bids']
        if {r['instance_id'] for r in inputs} - candidates.keys():
            parser.error('Missing retrieval candidates for selected claims')
    papers = {r['instance_id']: load_paper(r, root) for r in inputs}
    from src.context import select_context, serialize
    if args.dry_run:
        for r in inputs:
            p = papers[r['instance_id']]
            if args.method == 'baseline':
                _, info = select_context(p, r['claim']['text'], args.context_strategy, args.max_context_chars, args.top_k)
                n, chars = info['supplied_blocks'], info['context_chars']
            elif args.method == 'verification':
                ids = candidates[r['instance_id']]; index = {b['bid']: b for b in p['blocks']}
                if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or len(set(ids)) != len(ids) or not set(ids) <= index.keys():
                    parser.error('Invalid retrieval candidate IDs')
                n, chars = len(ids), len(serialize([index[b] for b in ids]))
                if chars > args.max_context_chars:
                    parser.error('Verification evidence exceeds explicit context budget')
            else:
                ids = retrieve(r, p, top_k=args.top_k, max_context_chars=args.max_context_chars)
                n = len(ids); index = {b['bid']: b for b in p['blocks']}
                chars = len(serialize([index[b] for b in ids]))
            print(f"{r['instance_id']} {r['paper_id']}: {n} blocks, {chars} context chars; no model call")
        return
    client = None
    if args.method != 'retrieval':
        settings = replace(LLMSettings.from_env(), temperature=args.temperature, max_output_tokens=args.max_output_tokens,
                           timeout_seconds=args.timeout_seconds, json_mode=args.json_mode, reasoning_effort=args.reasoning_effort, structured_output=args.structured_output)
        client = ChatClient(settings)
    output = local(args.output); output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        parser.error('Output exists; use a fresh path to preserve raw experiment results')
    # Exclusive create prevents accidental concurrent overwrite; flushed partial output survives failures.
    with output.open('x', encoding='utf-8') as stream:
        for row in inputs:
            p = papers[row['instance_id']]
            if args.method == 'baseline':
                result = annotate_baseline(row, p, client, local(args.logs_dir), args.context_strategy,
                                           args.max_context_chars, args.top_k)
            elif args.method == 'verification':
                ids = candidates[row['instance_id']]
                index = {b['bid']: b for b in p['blocks']}
                if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or len(set(ids)) != len(ids) or not set(ids) <= index.keys():
                    raise ValueError('Invalid retrieval candidate IDs')
                if len(serialize([index[b] for b in ids])) > args.max_context_chars:
                    raise ValueError('Verification evidence exceeds explicit context budget')
                result = verify_claim(row, p, ids, client, local(args.logs_dir))
            elif args.method == 'retrieval':
                ids = retrieve(row, p, top_k=args.top_k,
                               max_context_chars=args.max_context_chars,
                               log_dir=local(args.logs_dir) / 'retrieval')
                result = {'instance_id': row['instance_id'], 'candidate_bids': ids}
            else:
                result = annotate_agent(row, p, client, local(args.logs_dir),
                                        top_k=args.top_k, max_context_chars=args.max_context_chars)
            stream.write(json.dumps(result, ensure_ascii=False) + '\n'); stream.flush()
            print(f"{row['instance_id']}: saved")


if __name__ == '__main__':
    main()
