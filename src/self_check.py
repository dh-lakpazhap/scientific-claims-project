"""Independent model call that checks a provisional verdict against real article blocks."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

from .context import serialize
from .validation import parse_json, validate_prediction

ROOT = Path(__file__).resolve().parents[1]


def check_claim(instance, paper, candidate_bids, preliminary, client, log_dir):
    validate_prediction(preliminary, instance, paper, candidate_bids)
    by_id = {b['bid']: b for b in paper['blocks']}
    if len(set(candidate_bids)) != len(candidate_bids) or not set(candidate_bids) <= by_id.keys():
        raise ValueError('Invalid candidate IDs')
    prediction_schema = json.loads((ROOT / 'schemas' / 'prediction.schema.json').read_text(encoding='utf-8'))
    prediction_schema.pop('$schema', None)
    prediction_schema['properties']['instance_id'] = {'type': 'string', 'enum': [instance['instance_id']]}
    prediction_schema['properties']['predicted_eids']['items'] = {'type': 'string', 'enum': candidate_bids}
    if not candidate_bids:
        prediction_schema['properties']['predicted_eids']['maxItems'] = 0
    schema = {'type': 'object', 'additionalProperties': False,
              'required': ['requires_more_evidence', 'reason', 'prediction'],
              'properties': {
                  'requires_more_evidence': {'type': 'boolean'},
                  'reason': {'type': 'string', 'minLength': 1},
                  'prediction': prediction_schema}}
    prompt = (ROOT / 'prompts' / 'self_check.txt').read_text(encoding='utf-8')
    data = {'article_blocks': json.loads(serialize([by_id[x] for x in candidate_bids])),
            'paper_id': paper['paper_id'], 'claim': instance['claim']['text'],
            'preliminary_prediction': preliminary,
            'response_instructions': 'Return JSON matching this schema: ' + json.dumps(schema, ensure_ascii=False)}
    messages = [{'role': 'system', 'content': prompt},
                {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}]
    trace = {'stage': 'self_check', 'created_at_utc': datetime.now(timezone.utc).isoformat(),
             'instance_id': instance['instance_id'], 'paper_id': paper['paper_id'],
             'settings': client.settings.public(), 'messages': messages,
             'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
             'preliminary_prediction': preliminary, 'candidate_bids': candidate_bids,
             'status': 'started'}
    directory = Path(log_dir); directory.mkdir(parents=True, exist_ok=True)
    path = directory / (uuid.uuid4().hex + '.json')
    def save():
        path.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    save()
    try:
        if client.settings.structured_output:
            response = client.complete(messages, response_schema=schema)
        else:
            response = client.complete(messages)
        trace['raw'] = response
        if response.get('finish_reason') not in ('stop', None):
            raise ValueError('Self-check answer was truncated')
        answer = parse_json(response['text'])
        if not isinstance(answer, dict) or set(answer) != set(schema['required']):
            raise ValueError('Invalid self-check response fields')
        if type(answer['requires_more_evidence']) is not bool or not isinstance(answer['reason'], str) or not answer['reason'].strip():
            raise ValueError('Invalid self-check decision')
        validate_prediction(answer['prediction'], instance, paper, candidate_bids)
        trace.update(status='success', decision=answer,
                     changes={field: {'before': preliminary[field], 'after': answer['prediction'][field]}
                              for field in preliminary if preliminary[field] != answer['prediction'][field]})
        return answer
    except Exception as exc:
        trace.update(status='error', error_type=type(exc).__name__)
        raise
    finally:
        save()
