"""Separate retrieval, verification and self-check operations with bounded expansion."""
import json
from pathlib import Path
import uuid

from .retrieval import retrieve
from .verification import verify_claim
from .self_check import check_claim
from .validation import validate_prediction


def annotate_agent(instance, paper, client, log_dir, top_k=8, max_context_chars=12000):
    root = Path(log_dir)
    attempts = []
    previous_bids = None
    for pass_number in (1, 2):
        bids = retrieve(instance, paper, top_k=top_k * pass_number,
                        max_context_chars=max_context_chars,
                        log_dir=root / 'retrieval')
        if pass_number == 2 and bids == previous_bids:
            raise ValueError('Self-check requested expansion but retrieval found no additional blocks')
        preliminary = verify_claim(instance, paper, bids, client, root / 'verification',
                                   context_info={'strategy': 'bilingual_bm25_numeric_v1',
                                                 'selected_bids': bids, 'pass': pass_number},
                                   stage='verification')
        reviewed = check_claim(instance, paper, bids, preliminary, client, root / 'self_check')
        attempts.append({'pass': pass_number, 'candidate_bids': bids,
                         'preliminary': preliminary, 'self_check': reviewed})
        if not reviewed['requires_more_evidence']:
            final = validate_prediction(reviewed['prediction'], instance, paper, bids)
            directory = root / 'agent'; directory.mkdir(parents=True, exist_ok=True)
            (directory / (uuid.uuid4().hex + '.json')).write_text(
                json.dumps({'instance_id': instance['instance_id'], 'paper_id': paper['paper_id'],
                            'attempts': attempts, 'final': final}, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8')
            return final
        previous_bids = bids
    raise ValueError('Self-check still requests more evidence after bounded second pass')
