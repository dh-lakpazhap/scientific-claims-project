"""Participant 2 verification stage. It is not retrieval or self-check."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import uuid
from .context import serialize
from .validation import parse_json, validate_prediction

PROMPT = Path(__file__).resolve().parents[1] / 'prompts' / 'verification.txt'


def verify_claim(instance, paper, candidate_bids, client, log_dir, context_info=None, stage='verification'):
    if paper['paper_id'] != instance['paper_id']:
        raise ValueError('Article does not belong to input claim')
    if not isinstance(candidate_bids, list) or not all(isinstance(x, str) for x in candidate_bids):
        raise ValueError('candidate_bids must be a list of IDs from retrieval')
    if len(set(candidate_bids)) != len(candidate_bids):
        raise ValueError('Duplicate candidate ID')
    by_id = {b['bid']: b for b in paper['blocks']}
    if not set(candidate_bids) <= set(by_id):
        raise ValueError('Retrieval returned nonexistent evidence IDs')
    blocks = [by_id[eid] for eid in candidate_bids]  # source text, never caller-supplied rewrites
    prompt = PROMPT.read_text(encoding='utf-8')
    schema = json.loads((PROMPT.parents[1] / 'schemas' / 'prediction.schema.json').read_text(encoding='utf-8'))
    schema.pop('$schema', None)
    schema['properties']['instance_id'] = {'type': 'string', 'enum': [instance['instance_id']]}
    if candidate_bids:
        schema['properties']['predicted_eids']['items'] = {'type': 'string', 'enum': candidate_bids}
    else:
        schema['properties']['predicted_eids']['maxItems'] = 0
    # Put the task after the long article, preserving a JSON-decodable message.
    data = {'article_blocks': json.loads(serialize(blocks)),
            'instance_id': instance['instance_id'], 'paper_id': paper['paper_id'],
            'title': paper['title'], 'claim': instance['claim']['text'],
            'response_instructions': (
                'Проверь утверждение по блокам выше. Не копируй входные метаданные. '
                'Нужны verdict, confidence, predicted_eids, issue_tags, rationale_short и instance_id. '
                'Сохрани условия и ограничения вывода. Ответь одним JSON согласно схеме: '
                + json.dumps(schema, ensure_ascii=False))}
    messages = [{'role': 'system', 'content': prompt},
                {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}]
    trace = {'stage': stage, 'created_at_utc': datetime.now(timezone.utc).isoformat(),
             'instance_id': instance['instance_id'], 'paper_id': paper['paper_id'],
             'settings': client.settings.public(), 'messages': messages,
             'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
             'request_messages_sha256': hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
             'paper_sha256_canonical': hashlib.sha256(json.dumps(paper, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
             'context': context_info or {'strategy': 'external_retrieval', 'selected_bids': candidate_bids},
             'status': 'started'}
    # File names never interpolate input IDs. Each invocation gets its own trace.
    directory = Path(log_dir); directory.mkdir(parents=True, exist_ok=True)
    path = directory / (uuid.uuid4().hex + '.json')
    def save():
        path.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    save()
    try:
        if getattr(client.settings, 'structured_output', False):
            response = client.complete(messages, response_schema=schema)
        else:
            response = client.complete(messages)  # exactly one model call, no automatic repair
        trace['raw'] = response
        if response.get('finish_reason') not in ('stop', None):
            raise ValueError('LLM answer was truncated or interrupted; inspect raw trace')
        answer = parse_json(response['text'])
        validate_prediction(answer, instance, paper, candidate_bids)
        trace.update(status='success', prediction=answer)
        return answer
    except Exception as exc:
        trace.update(status='error', error_type=type(exc).__name__)
        # No fabricated insufficient prediction for technical failures.
        raise
    finally:
        save()
