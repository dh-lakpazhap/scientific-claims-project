"""Schema validation plus dynamic bid validation against each full article."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jsonschema
from src.paper_loader import load_inputs, load_paper
from src.validation import validate_prediction


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--kind', required=True, choices=['paper', 'input', 'prediction'])
    p.add_argument('--path', required=True)
    p.add_argument('--inputs')
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    a = p.parse_args(); root = a.root.resolve()
    def local(value):
        path = Path(value); return path if path.is_absolute() else root / path
    schema_name = {'paper': 'paper', 'input': 'claim_input', 'prediction': 'prediction'}[a.kind]
    schema = json.loads((root / 'schemas' / (schema_name + '.schema.json')).read_text())
    if a.kind == 'paper':
        paper = json.loads(local(a.path).read_text(encoding='utf-8'))
        jsonschema.validate(paper, schema)
        ids = [b['bid'] for b in paper['blocks']]
        if len(set(ids)) != len(ids): raise ValueError('Duplicate block IDs')
        print(f"Valid paper: {len(ids)} blocks"); return
    if a.kind == 'input':
        rows = load_inputs(local(a.path))
        for row in rows:
            jsonschema.validate(row, schema); load_paper(row, root)
        print(f'Valid inputs: {len(rows)}'); return
    if not a.inputs: p.error('prediction requires --inputs')
    inputs = {r['instance_id']: r for r in load_inputs(local(a.inputs))}
    seen = set()
    for line in local(a.path).read_text(encoding='utf-8-sig').splitlines():
        row = json.loads(line); jsonschema.validate(row, schema)
        key = row['instance_id']
        if key in seen or key not in inputs: raise ValueError('Duplicate/unknown prediction ID')
        seen.add(key)
        validate_prediction(row, inputs[key], load_paper(inputs[key], root))
    if not seen: raise ValueError('No predictions')
    print(f'Valid predictions: {len(seen)}; completeness must be checked for the intended run subset')


if __name__ == '__main__': main()
