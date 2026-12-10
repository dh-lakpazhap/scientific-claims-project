"""Search every block of one paper without using annotation files or source_location."""
import collections
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import uuid

from .context import serialize

# Generic bilingual vocabulary, independent of the selected papers and gold bids.
ALIASES = {
    'точность': 'accuracy', 'ошибка': 'error', 'ошибку': 'error',
    'ошибки': 'error', 'качество': 'performance', 'результат': 'result',
    'результаты': 'results', 'сравнении': 'comparison', 'сравнение': 'comparison',
    'модель': 'model', 'модели': 'model', 'моделей': 'models',
    'датасет': 'dataset', 'датасетов': 'datasets', 'данных': 'data',
    'обучения': 'training', 'обучение': 'training', 'обобщение': 'generalization',
    'предварительного': 'pretraining', 'примерах': 'examples',
    'примеров': 'examples', 'контексте': 'context', 'сдвиг': 'shift',
    'распределения': 'distribution', 'таблице': 'table', 'профилей': 'profiles',
    'неопределённости': 'uncertainty', 'случайный': 'random',
    'случайного': 'random', 'скрытых': 'missing', 'неизвестных': 'unknown',
    'новых': 'new', 'ограничений': 'constraints', 'инструкцию': 'instruction',
    'инструкций': 'instructions', 'вознаграждения': 'reward',
    'захвата': 'grasp', 'объекта': 'object', 'эпох': 'epochs',
    'демонстрационных': 'demonstration', 'траекторий': 'trajectories',
    'калибровки': 'calibration', 'неразмеченных': 'unlabeled',
    'размеченных': 'labeled', 'подгруппам': 'subgroups',
    'видеопамяти': 'memory', 'эффективности': 'efficiency',
}
TOKEN = re.compile(r"[^\W_]+(?:[.\-][^\W_]+)*", re.UNICODE)


def tokenize(value):
    value = re.sub(r'(?<=\d),(?=\d)', '.', value.casefold())
    return TOKEN.findall(value)


def query_terms(claim_text):
    original = tokenize(claim_text)
    # Foreign-language terms in the query get an English alias; named models and
    # measurements already written in Latin script retain their original spelling.
    terms = [t for t in original if not re.search('[а-яё]', t)]
    terms += [ALIASES[t] for t in original if t in ALIASES]
    return list(dict.fromkeys(terms))


def retrieve(instance, paper, *, top_k=8, max_context_chars=12000, log_dir=None):
    if paper['paper_id'] != instance['paper_id']:
        raise ValueError('Article does not belong to input claim')
    if top_k <= 0 or max_context_chars <= 0:
        raise ValueError('top_k and max_context_chars must be positive')
    blocks = paper['blocks']
    query = query_terms(instance['claim']['text'])
    docs = [collections.Counter(tokenize(b['text'])) for b in blocks]
    lengths = [sum(d.values()) for d in docs]
    avg = sum(lengths) / len(blocks) or 1
    df = {term: sum(term in doc for doc in docs) for term in query}
    ranked = []
    for position, (block, doc, length) in enumerate(zip(blocks, docs, lengths)):
        score = 0.0
        for term in query:
            frequency = doc[term]
            if not frequency:
                continue
            idf = math.log(1 + (len(blocks) - df[term] + .5) / (df[term] + .5))
            weight = 2 if any(c.isdigit() for c in term) else 1
            score += weight * idf * frequency * 2.5 / (frequency + 1.5 * (.25 + .75 * length / avg))
        ranked.append({'bid': block['bid'], 'score': round(score, 6), 'position': position})
    ranked.sort(key=lambda item: (-item['score'], item['position']))
    chosen = []
    for item in ranked:
        if item['score'] <= 0:
            break
        block = blocks[item['position']]
        if len(serialize(chosen + [block])) <= max_context_chars:
            chosen.append(block)
        if len(chosen) == top_k:
            break
    ids = [b['bid'] for b in chosen]
    if log_dir is not None:
        directory = Path(log_dir); directory.mkdir(parents=True, exist_ok=True)
        log = {
            'stage': 'retrieval', 'created_at_utc': datetime.now(timezone.utc).isoformat(),
            'instance_id': instance['instance_id'], 'paper_id': paper['paper_id'],
            'method': 'bilingual_bm25_numeric_v1', 'query_terms': query,
            'article_blocks_scanned': len(blocks), 'top_k': top_k,
            'max_context_chars': max_context_chars, 'selected_bids': ids,
            'selected_context_chars': len(serialize(chosen)),
            'ranking': [{'bid': x['bid'], 'score': x['score']} for x in ranked],
            'selected_blocks': [{'bid': b['bid'], 'kind': b['kind'], 'section': b['section'],
                                 'page': b['page'], 'text': b['text']} for b in chosen],
        }
        (directory / (uuid.uuid4().hex + '.json')).write_text(
            json.dumps(log, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return ids
