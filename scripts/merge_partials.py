"""Merge participants' real annotation JSONLs by instance_id without fabricating records."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.paper_loader import load_inputs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs', nargs='+', required=True, help='Actual participant JSONL files')
    p.add_argument('--claims', default='data/submission/inputs.jsonl')
    p.add_argument('--output', required=True)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    a = p.parse_args(); root = a.root.resolve()
    def local(value):
        path = Path(value); return path if path.is_absolute() else root / path
    expected = [r['instance_id'] for r in load_inputs(local(a.claims))]
    combined = {}
    for path in map(local, a.inputs):
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            row = json.loads(line); key = row['instance_id']
            if key in combined or key not in expected:
                raise ValueError(f'Duplicate/unknown instance_id {key} in {path}')
            combined[key] = row
    if set(combined) != set(expected):
        raise ValueError(f'Cannot write team file: missing {sorted(set(expected) - set(combined))}')
    output = local(a.output); output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        for key in expected:
            stream.write(json.dumps(combined[key], ensure_ascii=False) + '\n')
    print(f'Merged {len(combined)} real records into {output}')


if __name__ == '__main__': main()
