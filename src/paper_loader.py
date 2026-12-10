"""Load only declared article/claim data, never manual or final labels."""
import json
from pathlib import Path


def load_inputs(path):
    records, seen = [], set()
    for number, line in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            raise ValueError(f'Empty input line {number}')
        row = json.loads(line)
        if set(row) != {'instance_id', 'paper_id', 'article_path', 'claim'}:
            raise ValueError(f'Unexpected input fields on line {number}')
        if not all(isinstance(row[k], str) and row[k].strip() for k in ('instance_id', 'paper_id', 'article_path')):
            raise ValueError('Missing input ID/path')
        if not isinstance(row['claim'], dict) or set(row['claim']) != {'text', 'claim_type', 'source_location'}:
            raise ValueError('Invalid claim fields')
        if not all(isinstance(v, str) and v.strip() for v in row['claim'].values()):
            raise ValueError('Missing claim text/type/location')
        if row['instance_id'] in seen:
            raise ValueError('Duplicate instance_id')
        seen.add(row['instance_id']); records.append(row)
    if not records:
        raise ValueError('Empty input file')
    return records


def load_paper(instance, root):
    root = Path(root).resolve()
    path = (root / instance['article_path']).resolve()
    if not path.is_relative_to(root):
        raise ValueError('article_path escapes project root')
    paper = json.loads(path.read_text(encoding='utf-8'))
    if paper.get('paper_id') != instance['paper_id'] or not isinstance(paper.get('title'), str):
        raise ValueError('Article metadata mismatch')
    blocks = paper.get('blocks')
    if not isinstance(blocks, list) or not blocks:
        raise ValueError('Article has no blocks')
    ids = set()
    for b in blocks:
        if not isinstance(b, dict) or not all(k in b for k in ('bid', 'kind', 'section', 'page', 'text')):
            raise ValueError('Invalid article block')
        if not isinstance(b['bid'], str) or not isinstance(b['text'], str) or not b['text'].strip() or b['bid'] in ids:
            raise ValueError('Invalid/duplicate article block')
        ids.add(b['bid'])
    return paper
