"""Check team completeness; do not substitute partial files for final records."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jsonschema

from src.paper_loader import load_inputs, load_paper
from src.validation import validate_prediction

KINDS = {'manual': 'manual', 'llm_raw': None, 'llm_corrected': 'llm_corrected',
         'agent_raw': None, 'agent_corrected': 'agent_corrected',
         'reviews': None, 'final_annotations': 'final'}


def load_jsonl(path):
    result = {}
    for line_no, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            raise ValueError(f'Empty line in {path}:{line_no}')
        row = json.loads(line)
        key = row.get('instance_id')
        if not isinstance(key, str) or key in result:
            raise ValueError(f'Missing/duplicate instance_id in {path}:{line_no}')
        result[key] = row
    return result


def check(data_dir, root):
    inputs = {x['instance_id']: x for x in load_inputs(data_dir / 'inputs.jsonl')}
    paper = {key: load_paper(row, root) for key, row in inputs.items()}
    schemas = {kind: json.loads((root / 'schemas' / (kind + '.schema.json')).read_text())
               for kind in ('student_annotation', 'review', 'prediction')}
    status = {'inputs': len(inputs), 'complete': True, 'files': {}}
    loaded = {}
    for name, method in KINDS.items():
        path = data_dir / (name + '.jsonl')
        if not path.exists():
            status['files'][name] = {'records': 0, 'missing': sorted(inputs)}
            status['complete'] = False
            continue
        rows = load_jsonl(path)
        if set(rows) - set(inputs):
            raise ValueError(f'{name} has unknown instance_id')
        missing = sorted(set(inputs) - set(rows))
        status['files'][name] = {'records': len(rows), 'missing': missing}
        if missing: status['complete'] = False
        for key, row in rows.items():
            if name in ('llm_raw', 'agent_raw'):
                jsonschema.validate(row, schemas['prediction'])
                validate_prediction(row, inputs[key], paper[key])
            elif name == 'reviews':
                jsonschema.validate(row, schemas['review'])
                if row['reviewer_id'] == row['author_id'] or row['source_checked'] is not True:
                    raise ValueError(f'Review not independent/source checked: {key}')
            else:
                jsonschema.validate(row, schemas['student_annotation'])
                if row['method'] != method:
                    raise ValueError(f'Wrong annotation method: {key}')
                known = {b['bid'] for b in paper[key]['blocks']}
                if not set(row['supporting_eids']) <= known:
                    raise ValueError(f'Unknown article bid in {name}: {key}')
                if name == 'final_annotations' and (row['reviewer_id'] == row['annotator_id'] or row['review_status'] not in ('agreed', 'resolved')):
                    raise ValueError(f'Final annotation lacks independent agreement: {key}')
        loaded[name] = rows
    if 'reviews' in loaded and 'manual' in loaded:
        for key, review in loaded['reviews'].items():
            if key in loaded['manual'] and loaded['manual'][key]['annotator_id'] != review['author_id']:
                raise ValueError(f'Review author differs from manual annotator: {key}')
    if 'final_annotations' in loaded and 'reviews' in loaded:
        for key, final in loaded['final_annotations'].items():
            if key in loaded['reviews'] and final['reviewer_id'] != loaded['reviews'][key]['reviewer_id']:
                raise ValueError(f'Final reviewer differs from independent reviewer: {key}')
    return status


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--data-dir', default='data/submission')
    p.add_argument('--allow-incomplete', action='store_true')
    a = p.parse_args(); root = a.root.resolve()
    data = Path(a.data_dir)
    if not data.is_absolute(): data = root / data
    result = check(data, root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result['complete'] and not a.allow_incomplete:
        p.exit(1, 'Submission incomplete. Complete the missing records and retry.\n')


if __name__ == '__main__': main()
