import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from src.baseline import annotate_baseline
from src.context import select_context
from src.llm_client import ChatClient, LLMSettings
from src.validation import validate_prediction, parse_json
from src.verification import verify_claim


def fixtures():
    instance = {'instance_id': 'synthetic_1', 'paper_id': 'SYNTH', 'article_path': 'paper.json',
                'claim': {'text': 'Method Z accuracy is 82%.', 'claim_type': 'numerical_performance',
                          'source_location': 'PRIVATE_ORIGIN_LOCATOR'}}
    paper = {'paper_id': 'SYNTH', 'title': 'Synthetic experiment', 'blocks': [
        {'bid': 'b001', 'kind': 'text', 'section': 'Methods', 'page': 1, 'text': 'Method Z is evaluated on Dataset A.'},
        {'bid': 'b002', 'kind': 'table', 'section': 'Results', 'page': 2, 'text': 'Method Z accuracy on Dataset A: 82%.'}]}
    answer = {'instance_id': 'synthetic_1', 'verdict': 'warranted', 'confidence': .9,
              'predicted_eids': ['b002'], 'issue_tags': [], 'rationale_short': '82% in Results.'}
    return instance, paper, answer


class FakeClient:
    def __init__(self, answer, finish='stop'):
        self.settings = LLMSettings(base_url='http://localhost:11434/v1', model='TEST_ONLY')
        self.answer, self.calls, self.finish = answer, [], finish
    def complete(self, messages):
        self.calls.append(messages)
        return {'text': json.dumps(self.answer), 'finish_reason': self.finish,
                'provider_response': {'test_only': True}, 'usage': {}, 'elapsed_seconds': 0}


class PipelineTests(unittest.TestCase):
    def test_baseline_single_call_and_no_origin_locator(self):
        i, p, a = fixtures(); client = FakeClient(a)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(annotate_baseline(i, p, client, d), a)
            self.assertEqual(len(client.calls), 1)
            self.assertNotIn('PRIVATE_ORIGIN_LOCATOR', json.dumps(client.calls))
            trace = json.loads(next(Path(d).glob('*.json')).read_text())
            self.assertEqual(trace['context']['selected_bids'], ['b001', 'b002'])
            self.assertEqual(trace['raw']['text'], json.dumps(a))
            self.assertEqual(trace['status'], 'success')

    def test_nonexistent_or_unsupplied_evidence_rejected(self):
        i, p, a = fixtures()
        for eid in ['b999', 'b001']:
            a['predicted_eids'] = [eid]
            with self.assertRaises(ValueError):
                validate_prediction(a, i, p, ['b002'])

    def test_malformed_model_answer_logged_not_repaired(self):
        i, p, a = fixtures(); a['confidence'] = True
        client = FakeClient(a)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                verify_claim(i, p, ['b002'], client, d)
            trace = json.loads(next(Path(d).glob('*.json')).read_text())
            self.assertEqual(trace['status'], 'error')
            self.assertIn('raw', trace)
            self.assertNotIn('prediction', trace)
            self.assertEqual(len(client.calls), 1)

    def test_truncation_is_technical_failure(self):
        i, p, a = fixtures()
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                verify_claim(i, p, ['b002'], FakeClient(a, 'length'), d)

    def test_empty_evidence_insufficient_allowed(self):
        i, p, a = fixtures(); a.update(verdict='insufficient', predicted_eids=[])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(verify_claim(i, p, [], FakeClient(a), d)['verdict'], 'insufficient')
        a['verdict'] = 'warranted'
        with self.assertRaises(ValueError):
            validate_prediction(a, i, p)

    def test_full_article_not_silently_truncated(self):
        _, p, _ = fixtures()
        with self.assertRaises(ValueError):
            select_context(p, 'Z', 'full', max_chars=50)
        selected, info = select_context(p, 'accuracy 82', 'bm25', max_chars=1000, top_k=1)
        self.assertEqual(selected[0]['bid'], 'b002')
        self.assertEqual(info['omitted_bids'], ['b001'])

    def test_duplicate_keys_and_nan_rejected(self):
        for text in ['{"x":1,"x":2}', '{"x":NaN}']:
            with self.assertRaises(ValueError): parse_json(text)

    def test_http_transport_payload_usage_and_no_secret_in_trace(self):
        i, p, a = fixtures(); received = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                body = json.dumps({'model': 'synthetic-model', 'choices': [{'message': {'content': json.dumps(a)}, 'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 100, 'completion_tokens': 20}}).encode()
                self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self, *args): pass
        server = HTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        try:
            client = ChatClient(LLMSettings(base_url=f'http://127.0.0.1:{server.server_port}/v1', model='synthetic-model', api_key='TEST_SECRET', json_mode=True, reasoning_effort='none'))
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(annotate_baseline(i, p, client, d), a)
                log = next(Path(d).glob('*.json')).read_text()
                self.assertNotIn('TEST_SECRET', log)
                self.assertEqual(json.loads(log)['raw']['usage']['prompt_tokens'], 100)
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0][0], '/v1/chat/completions')
            self.assertEqual(received[0][1]['reasoning_effort'], 'none')
            self.assertEqual(received[0][1]['response_format'], {'type': 'json_object'})
        finally:
            server.shutdown(); server.server_close(); worker.join()


if __name__ == '__main__': unittest.main()
