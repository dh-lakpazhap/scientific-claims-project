"""Validate the Part 1 dataset; run from any working directory."""
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath

import jsonschema

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path):
    rows = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            raise ValueError(f'{path}:{number}: empty line')
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError(f'{path}:{number}: expected a JSON object')
        rows.append(row)
    return rows


def main():
    inputs = read_jsonl(ROOT / 'data/submission/inputs.jsonl')
    sources = read_jsonl(ROOT / 'data/submission/paper_sources.jsonl')
    input_schema = json.loads((ROOT / 'schemas/claim_input.schema.json').read_text(encoding='utf-8'))
    paper_schema = json.loads((ROOT / 'schemas/paper.schema.json').read_text(encoding='utf-8'))
    assert inputs and sources
    assert len({s['paper_id'] for s in sources}) == len(sources)
    assert len({s['source'] for s in sources}) == len(sources)
    assert len({s['title'] for s in sources}) == len(sources)
    assert len({r['instance_id'] for r in inputs}) == len(inputs)
    assert len({r['claim']['text'] for r in inputs}) == len(inputs)
    expected_sources = {s['paper_id']: s for s in json.loads((ROOT / 'sources.json').read_text(encoding='utf-8'))}
    counts = collections.Counter(r['paper_id'] for r in inputs)
    assert counts == {paper_id: 6 for paper_id in expected_sources}
    assert {s['paper_id'] for s in sources} == set(expected_sources)
    papers = {}
    for source in sources:
        assert set(source) == {'paper_id', 'title', 'source', 'authors', 'year', 'version'}
        assert all(source[k] == expected_sources[source['paper_id']][k] for k in source)
        assert source['authors'] and all(isinstance(a, str) and a.strip() for a in source['authors'])
        assert isinstance(source['year'], int)
        assert source['source'].startswith('https://')
        path = ROOT / 'data/papers' / (source['paper_id'] + '.json')
        paper = json.loads(path.read_text(encoding='utf-8'))
        jsonschema.validate(paper, paper_schema)
        assert paper['paper_id'] == source['paper_id'] and paper['title'] == source['title']
        bids = [b['bid'] for b in paper['blocks']]
        assert len(bids) == len(set(bids))
        assert all(b['text'].strip() and b['section'].strip() for b in paper['blocks'])
        papers[source['paper_id']] = paper
    for row in inputs:
        jsonschema.validate(row, input_schema)
        assert row['paper_id'] in papers
        rel = PurePosixPath(row['article_path'])
        assert not rel.is_absolute() and '..' not in rel.parts
        assert row['article_path'] == f"data/papers/{row['paper_id']}.json"
        assert (ROOT / row['article_path']).is_file()
        assert all(v.strip() for v in row['claim'].values())
    result = {
        'status': 'passed', 'inputs': len(inputs), 'papers': len(sources),
        'claims_per_paper': dict(sorted(counts.items())),
        'claim_types': dict(sorted(collections.Counter(r['claim']['claim_type'] for r in inputs).items())),
        'total_blocks': sum(len(p['blocks']) for p in papers.values()),
        'unique_instance_ids': True, 'unique_claim_texts': True,
        'all_article_paths_resolve': True, 'metadata_matches_sources': True,
        'input_schema_valid': True, 'paper_schemas_valid': True,
        'no_extra_input_fields_or_manual_answers': True,
        'article_sha256': {pid: hashlib.sha256((ROOT / f'data/papers/{pid}.json').read_bytes()).hexdigest() for pid in sorted(papers)}
    }
    (ROOT / 'reports/point6_validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
