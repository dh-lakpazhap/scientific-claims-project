"""Score raw predictions against independently agreed final annotations."""
import argparse
import collections
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.paper_loader import load_inputs, load_paper
from src.validation import validate_prediction

LABELS = ['warranted', 'overclaimed', 'contradicted', 'insufficient']


def read_records(path):
    rows = [json.loads(l) for l in Path(path).read_text(encoding='utf-8-sig').splitlines()]
    result = {r['instance_id']: r for r in rows}
    if len(result) != len(rows) or not rows:
        raise ValueError('Empty file or duplicate instance_id')
    return result


def compare(predictions, gold):
    if predictions.keys() != gold.keys():
        raise ValueError('Prediction and gold IDs must match exactly; do not silently drop failures')
    counts = collections.Counter(); confusion = {label: {x: 0 for x in LABELS} for label in LABELS}
    per_claim = []
    for key, g in gold.items():
        p = predictions[key]
        if g['verdict'] not in LABELS or p['verdict'] not in LABELS:
            raise ValueError('Invalid verdict')
        pred, truth = set(p['predicted_eids']), set(g['supporting_eids'])
        hit = len(pred & truth)
        counts.update(evidence_hits=hit, evidence_predicted=len(pred), evidence_gold=len(truth),
                      verdict_correct=int(p['verdict'] == g['verdict']))
        confusion[g['verdict']][p['verdict']] += 1
        per_claim.append({'instance_id': key, 'gold_verdict': g['verdict'], 'predicted_verdict': p['verdict'],
                          'evidence_hits': hit, 'evidence_predicted': len(pred), 'evidence_gold': len(truth),
                          'missed_bids': sorted(truth - pred), 'extra_bids': sorted(pred - truth)})
    f1 = {}
    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[g][label] for g in LABELS if g != label)
        fn = sum(confusion[label][p] for p in LABELS if p != label)
        f1[label] = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0
    def ratio(a, b): return a / b if b else None
    n = len(gold)
    return {'instances': n, 'verdict_correct': counts['verdict_correct'],
            'accuracy': counts['verdict_correct'] / n,
            'evidence_counts': dict(counts),
            'evidence_micro_precision': ratio(counts['evidence_hits'], counts['evidence_predicted']),
            'evidence_micro_recall': ratio(counts['evidence_hits'], counts['evidence_gold']),
            'f1_per_class': f1, 'macro_f1_all_four_classes': sum(f1.values()) / 4,
            'gold_class_distribution': dict(collections.Counter(g['verdict'] for g in gold.values())),
            'confusion_matrix': confusion, 'per_claim': per_claim,
            'conventions': 'Micro evidence metrics over block IDs. Undefined denominator -> null. Macro-F1 uses all 4 labels, zero for absent classes. Different valid evidence may not match gold IDs.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', required=True)
    parser.add_argument('--gold', required=True)
    parser.add_argument('--predictions', required=True)
    parser.add_argument('--corrected', help='Optional human-corrected file for this method')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', required=True)
    a = parser.parse_args()
    root = a.root.resolve()
    def local(value):
        p = Path(value); return p if p.is_absolute() else root / p
    gold = read_records(local(a.gold)); predictions = read_records(local(a.predictions))
    inputs = {r['instance_id']: r for r in load_inputs(local(a.inputs))}
    if not gold.keys() <= inputs.keys():
        raise ValueError('Unknown gold IDs')
    for key, g in gold.items():
        if g.get('method') != 'final' or g.get('review_status') not in ('agreed', 'resolved') or not g.get('reviewer_id') or not g.get('annotator_id') or g['reviewer_id'] == g['annotator_id']:
            raise ValueError('Gold must be final and independently agreed/resolved')
        paper = load_paper(inputs[key], root)
        if not isinstance(g['supporting_eids'], list) or not all(isinstance(x, str) for x in g['supporting_eids']) or len(set(g['supporting_eids'])) != len(g['supporting_eids']) or not set(g['supporting_eids']) <= {b['bid'] for b in paper['blocks']}:
            raise ValueError('Invalid gold evidence')
        if key in predictions:
            validate_prediction(predictions[key], inputs[key], paper)
    report = compare(predictions, gold)
    if a.corrected:
        corrected = read_records(local(a.corrected))
        if corrected.keys() != predictions.keys(): raise ValueError('Corrected IDs do not match raw IDs')
        times = []
        for key, r in corrected.items():
            if r.get('method') not in ('llm_corrected', 'agent_corrected'):
                raise ValueError('Expected method-specific corrected annotations')
            if r.get('verdict') not in LABELS or not isinstance(r.get('supporting_eids'), list):
                raise ValueError('Invalid corrected annotation')
            known = {b['bid'] for b in load_paper(inputs[key], root)['blocks']}
            if not all(isinstance(x, str) for x in r['supporting_eids']) or not set(r['supporting_eids']) <= known:
                raise ValueError('Unknown corrected evidence')
            t = r.get('human_minutes')
            if type(t) not in (int, float) or not __import__('math').isfinite(t) or t < 0: raise ValueError('Actual human_minutes required')
            times.append(t)
        report['human_corrections'] = {
            'verdict_changes': sum(corrected[k]['verdict'] != predictions[k]['verdict'] for k in corrected),
            'evidence_set_changes': sum(set(corrected[k]['supporting_eids']) != set(predictions[k]['predicted_eids']) for k in corrected),
            'total_minutes': sum(times), 'mean_minutes': sum(times) / len(times)}
    path = local(a.output); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f: json.dump(report, f, ensure_ascii=False, indent=2); f.write('\n')
    print(f"Scored {report['instances']} claims")


if __name__ == '__main__': main()
