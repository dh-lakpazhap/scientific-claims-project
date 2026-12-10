import unittest
from scripts.score import compare


class ScoreTests(unittest.TestCase):
    def test_verdict_and_evidence_are_scored_independently(self):
        p = {'a': {'verdict': 'warranted', 'predicted_eids': ['b1', 'b3']},
             'b': {'verdict': 'contradicted', 'predicted_eids': ['b4']}}
        g = {'a': {'verdict': 'warranted', 'supporting_eids': ['b1', 'b2']},
             'b': {'verdict': 'warranted', 'supporting_eids': ['b4']}}
        r = compare(p, g)
        self.assertEqual(r['accuracy'], .5)
        self.assertAlmostEqual(r['evidence_micro_precision'], 2/3)
        self.assertAlmostEqual(r['evidence_micro_recall'], 2/3)
        self.assertEqual(r['per_claim'][0]['missed_bids'], ['b2'])

    def test_missing_predictions_are_not_dropped(self):
        with self.assertRaises(ValueError): compare({}, {'a': {'verdict': 'insufficient', 'supporting_eids': []}})

    def test_no_evidence_has_undefined_retrieval_ratios(self):
        r = compare({'a': {'verdict': 'insufficient', 'predicted_eids': []}},
                    {'a': {'verdict': 'insufficient', 'supporting_eids': []}})
        self.assertIsNone(r['evidence_micro_precision'])
        self.assertEqual(r['accuracy'], 1)
