"""Evaluate completed robustness runs; variants must be approved by a second student."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.paper_loader import load_inputs, load_paper
from src.validation import validate_prediction
from scripts.score import read_records

TRANSFORMATIONS = {'claim_paraphrase', 'article_format'}


def compute(root, manifest_path, variant_inputs_path, variant_predictions_path,
            original_predictions_path, final_path):
    originals = {r['instance_id']: r for r in load_inputs(root / 'data/submission/inputs.jsonl')}
    variants = {r['instance_id']: r for r in load_inputs(variant_inputs_path)}
    predictions = read_records(variant_predictions_path)
    raw = read_records(original_predictions_path)
    gold = read_records(final_path)
    manifest = [json.loads(l) for l in manifest_path.read_text(encoding='utf-8-sig').splitlines()]
    if len(manifest) < 16 or len({m['source_instance_id'] for m in manifest}) < 8:
        raise ValueError('Need at least eight source claims and sixteen variants')
    ids = {m['variant_instance_id'] for m in manifest}
    if len(ids) != len(manifest) or ids != predictions.keys() or ids != variants.keys():
        raise ValueError('Manifest, variant inputs and predictions must have identical IDs')
    grouped = {}
    results = []
    for m in manifest:
        source, variant = m['source_instance_id'], m['variant_instance_id']
        if source not in originals or source not in raw or source not in gold:
            raise ValueError(f'Missing original or agreed reference: {source}')
        if m['transformation'] not in TRANSFORMATIONS or m.get('semantic_equivalence_checked') is not True or not m.get('checked_by'):
            raise ValueError(f'Variant lacks approved semantic equivalence: {variant}')
        if m['checked_by'] == gold[source].get('annotator_id'):
            raise ValueError(f'Variant not independently checked: {variant}')
        grouped.setdefault(source, set()).add(m['transformation'])
        before, after = originals[source], variants[variant]
        if before['paper_id'] != after['paper_id']:
            raise ValueError('Variant changes article identity')
        if m['transformation'] == 'claim_paraphrase' and before['article_path'] != after['article_path']:
            raise ValueError('Paraphrase must use original article')
        if m['transformation'] == 'article_format' and before['article_path'] == after['article_path']:
            raise ValueError('Formatting must use separate article copy')
        original_paper = load_paper(before, root); variant_paper = load_paper(after, root)
        if [b['bid'] for b in original_paper['blocks']] != [b['bid'] for b in variant_paper['blocks']]:
            raise ValueError('Formatting changed the article block IDs/order')
        validate_prediction(raw[source], before, original_paper)
        validate_prediction(predictions[variant], after, variant_paper)
        reference = gold[source]
        if reference.get('method') != 'final' or reference.get('review_status') not in ('agreed', 'resolved'):
            raise ValueError('Robustness requires independently agreed final annotations')
        results.append({'source_instance_id': source, 'variant_instance_id': variant,
                        'transformation': m['transformation'],
                        'verdict_unchanged': raw[source]['verdict'] == predictions[variant]['verdict'],
                        'evidence_set_unchanged': set(raw[source]['predicted_eids']) == set(predictions[variant]['predicted_eids']),
                        'correct_before': raw[source]['verdict'] == reference['verdict'],
                        'correct_after': predictions[variant]['verdict'] == reference['verdict']})
    if any(v != TRANSFORMATIONS for v in grouped.values()):
        raise ValueError('Every source claim needs both transformation types')
    def summary(items):
        n = len(items)
        return {'variants': n, 'verdict_unchanged': sum(x['verdict_unchanged'] for x in items),
                'evidence_set_unchanged': sum(x['evidence_set_unchanged'] for x in items),
                'correct_before': sum(x['correct_before'] for x in items),
                'correct_after': sum(x['correct_after'] for x in items),
                'verdict_unchanged_fraction': sum(x['verdict_unchanged'] for x in items) / n,
                'evidence_set_unchanged_fraction': sum(x['evidence_set_unchanged'] for x in items) / n,
                'accuracy_before': sum(x['correct_before'] for x in items) / n,
                'accuracy_after': sum(x['correct_after'] for x in items) / n}
    return {'distinct_source_claims': len(grouped), 'overall': summary(results),
            'by_transformation': {kind: summary([r for r in results if r['transformation'] == kind])
                                  for kind in sorted(TRANSFORMATIONS)}, 'per_variant': results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--manifest', default='data/robustness/manifest.jsonl')
    p.add_argument('--inputs', default='data/robustness/inputs.jsonl')
    p.add_argument('--predictions', default='data/robustness/predictions.jsonl')
    p.add_argument('--original', default='data/submission/agent_raw.jsonl')
    p.add_argument('--gold', default='data/submission/final_annotations.jsonl')
    p.add_argument('--output', required=True)
    a = p.parse_args(); root = a.root.resolve()
    def local(value):
        path = Path(value); return path if path.is_absolute() else root / path
    result = compute(root, local(a.manifest), local(a.inputs), local(a.predictions),
                     local(a.original), local(a.gold))
    out = local(a.output);out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2);stream.write('\n')
    print(json.dumps(result['overall'], indent=2))


if __name__ == '__main__': main()
