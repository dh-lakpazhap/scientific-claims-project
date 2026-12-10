"""Fixed baseline context policy. No human evidence IDs or labels are used."""
import collections
import json
import math
import re


def compact(block):
    return {k: block[k] for k in ('bid', 'kind', 'section', 'page', 'text')}


def serialize(blocks):
    return json.dumps([compact(b) for b in blocks], ensure_ascii=False, separators=(',', ':'))


def tokenize(text):
    return re.findall(r'[^\W_]+(?:[.\-][^\W_]+)*', text.casefold(), flags=re.UNICODE)


def select_context(paper, claim_text, strategy='full', max_chars=300000, top_k=40):
    blocks = paper['blocks']
    if max_chars <= 0 or top_k <= 0:
        raise ValueError('Context budget and top_k must be positive')
    if strategy == 'full':
        if len(serialize(blocks)) > max_chars:
            raise ValueError('Full article exceeds max_context_chars; increase budget or explicitly use bm25')
        chosen = blocks
        ranked = [{'bid': b['bid'], 'score': None} for b in blocks]
    elif strategy == 'bm25':
        docs = [collections.Counter(tokenize(b['text'])) for b in blocks]
        lens = [sum(d.values()) for d in docs]
        avg = sum(lens) / len(lens) or 1
        query = set(tokenize(claim_text))
        df = {term: sum(term in d for d in docs) for term in query}
        scores = []
        for b, counts, length in zip(blocks, docs, lens):
            score = 0.0
            for term in query:
                freq = counts[term]
                idf = math.log(1 + (len(docs) - df[term] + .5) / (df[term] + .5))
                score += idf * freq * 2.5 / (freq + 1.5 * (.25 + .75 * length / avg))
            scores.append({'bid': b['bid'], 'score': score})
        ranked = sorted(scores, key=lambda x: -x['score'])
        by_id = {b['bid']: b for b in blocks}
        chosen = []
        for item in ranked:
            trial = chosen + [by_id[item['bid']]]
            if len(serialize(trial)) <= max_chars:
                chosen = trial
            if len(chosen) == top_k:
                break
        selected = {b['bid'] for b in chosen}
        chosen = [b for b in blocks if b['bid'] in selected]  # original reading order
        if not chosen:
            raise ValueError('No complete block fits the context budget')
    else:
        raise ValueError('Unknown context strategy')
    ids = {b['bid'] for b in chosen}
    return chosen, {'strategy': strategy, 'max_context_chars': max_chars, 'top_k': top_k,
                    'selected_bids': [b['bid'] for b in chosen],
                    'omitted_bids': [b['bid'] for b in blocks if b['bid'] not in ids],
                    'article_blocks': len(blocks), 'supplied_blocks': len(chosen),
                    'context_chars': len(serialize(chosen)), 'ranking': ranked}
