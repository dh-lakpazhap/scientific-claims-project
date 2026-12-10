"""Validate predictions without correcting or inventing model answers."""
import json
import math

VERDICTS = {'warranted', 'overclaimed', 'contradicted', 'insufficient'}
ISSUE_TAGS = {'numerical_inconsistency', 'unsupported_generalization',
              'evidence_missing_or_incomplete', 'condition_mismatch',
              'metric_mismatch', 'source_inconsistency'}
FIELDS = {'instance_id', 'verdict', 'confidence', 'predicted_eids', 'issue_tags', 'rationale_short'}


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key: {key}')
        obj[key] = value
    return obj


def parse_json(text):
    text = text.strip()
    if text.startswith('```'):
        lines = text.splitlines()
        if lines[0].lower() not in ('```json', '```') or lines[-1] != '```':
            raise ValueError('Malformed JSON code fence')
        text = '\n'.join(lines[1:-1])
    return json.loads(text, object_pairs_hook=_unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def validate_prediction(answer, instance, paper, supplied_bids=None):
    if not isinstance(answer, dict) or set(answer) != FIELDS:
        raise ValueError('Prediction must contain exactly the six required fields')
    if answer['instance_id'] != instance['instance_id']:
        raise ValueError('Wrong instance_id')
    if not isinstance(answer['verdict'], str) or answer['verdict'] not in VERDICTS:
        raise ValueError('Invalid verdict')
    confidence = answer['confidence']
    if type(confidence) not in (int, float) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError('confidence must be a finite number in [0, 1]')
    bids = answer['predicted_eids']
    if not isinstance(bids, list) or not all(isinstance(b, str) for b in bids) or len(bids) != len(set(bids)):
        raise ValueError('predicted_eids must be distinct strings')
    actual = {b['bid'] for b in paper['blocks']}
    if not set(bids) <= actual:
        raise ValueError('Evidence ID not found in article')
    if supplied_bids is not None and not set(bids) <= set(supplied_bids):
        raise ValueError('Model cited a block it was not supplied')
    if answer['verdict'] != 'insufficient' and not bids:
        raise ValueError('A non-insufficient verdict needs evidence')
    tags = answer['issue_tags']
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags) or len(set(tags)) != len(tags) or not set(tags) <= ISSUE_TAGS:
        raise ValueError('Invalid issue_tags')
    if not isinstance(answer['rationale_short'], str) or not answer['rationale_short'].strip():
        raise ValueError('Missing rationale_short')
    return answer
