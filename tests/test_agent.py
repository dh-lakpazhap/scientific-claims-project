import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from src.agent import annotate_agent
from src.llm_client import LLMSettings
from src.retrieval import retrieve
from src.self_check import check_claim
from test_pipeline import fixtures


class SequenceClient:
    def __init__(self, answers):
        self.settings = LLMSettings(base_url='http://localhost/v1', model='SYNTHETIC_TEST_ONLY')
        self.answers = list(answers)
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        return {'text': json.dumps(self.answers.pop(0)), 'finish_reason': 'stop',
                'provider_response': {'synthetic_test_only': True}, 'usage': {}, 'elapsed_seconds': 0}


class AgentTests(unittest.TestCase):
    def test_agent_cli_writes_only_final_answer_after_two_http_calls(self):
        instance, paper, right = fixtures()
        wrong = dict(right, verdict='overclaimed', rationale_short='Preliminary interpretation')
        calls = []
        responses = [wrong, {'requires_more_evidence': False, 'reason': 'Exact metric confirms claim',
                             'prediction': right}]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                calls.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                answer = responses.pop(0)
                body = json.dumps({'choices': [{'message': {'content': json.dumps(answer)},
                                                'finish_reason': 'stop'}]}).encode()
                self.send_response(200); self.send_header('Content-Length', str(len(body)))
                self.end_headers(); self.wfile.write(body)
            def log_message(self, *args): pass
        server = HTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                (root / 'paper.json').write_text(json.dumps(paper))
                (root / 'inputs.jsonl').write_text(json.dumps(instance) + '\n')
                env = dict(os.environ, LLM_BASE_URL=f'http://127.0.0.1:{server.server_port}/v1',
                           LLM_MODEL='SYNTHETIC_TEST_ONLY', LLM_API_KEY='')
                cmd = [sys.executable, str(Path(__file__).resolve().parents[1] / 'run.py'),
                       '--root', d, '--method', 'agent', '--input', 'inputs.jsonl',
                       '--output', 'agent.jsonl', '--logs-dir', 'logs', '--top-k', '1']
                process = subprocess.run(cmd, env=env, text=True, capture_output=True)
                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertEqual(json.loads((root / 'agent.jsonl').read_text()), right)
                self.assertEqual(len(calls), 2)
                self.assertTrue(list((root / 'logs' / 'self_check').glob('*.json')))
        finally:
            server.shutdown(); server.server_close(); worker.join()

    def test_search_reads_full_paper_without_origin_locator(self):
        instance, paper, _ = fixtures()
        with tempfile.TemporaryDirectory() as d:
            bids = retrieve(instance, paper, top_k=1, log_dir=d)
            self.assertEqual(bids, ['b002'])
            log = json.loads(next(Path(d).glob('*.json')).read_text())
            self.assertEqual(log['article_blocks_scanned'], 2)
            self.assertNotIn('PRIVATE_ORIGIN_LOCATOR', json.dumps(log))

    def test_agent_has_separate_verification_and_self_check_and_logs(self):
        instance, paper, right = fixtures()
        wrong = dict(right, verdict='overclaimed', rationale_short='Too broad')
        client = SequenceClient([wrong, {'requires_more_evidence': False,
                                         'reason': 'Exact numerical evidence supports claim.',
                                         'prediction': right}])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(annotate_agent(instance, paper, client, d, top_k=1), right)
            self.assertEqual(len(client.calls), 2)
            self.assertTrue(list((Path(d) / 'retrieval').glob('*.json')))
            verification = json.loads(next((Path(d) / 'verification').glob('*.json')).read_text())
            self_check = json.loads(next((Path(d) / 'self_check').glob('*.json')).read_text())
            self.assertEqual(verification['prediction'], wrong)
            self.assertEqual(self_check['decision']['prediction'], right)
            self.assertNotIn('PRIVATE_ORIGIN_LOCATOR', json.dumps(client.calls))

    def test_self_check_rejects_nonexistent_evidence_and_logs_error(self):
        instance, paper, right = fixtures()
        invalid = dict(right, predicted_eids=['b999'])
        client = SequenceClient([{'requires_more_evidence': False, 'reason': 'Test',
                                  'prediction': invalid}])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                check_claim(instance, paper, ['b002'], right, client, d)
            log = json.loads(next(Path(d).glob('*.json')).read_text())
            self.assertEqual(log['status'], 'error')

    def test_second_pass_expands_candidate_search(self):
        instance, paper, right = fixtures()
        paper['blocks'].append({'bid': 'b003', 'kind': 'text', 'section': 'Results',
                                'page': 3, 'text': 'Method Z accuracy is 82% on Dataset B.'})
        incomplete = dict(right, verdict='insufficient', predicted_eids=[], rationale_short='Need more evidence')
        client = SequenceClient([incomplete, {'requires_more_evidence': True, 'reason': 'Find more blocks',
                                              'prediction': incomplete},
                                 right, {'requires_more_evidence': False, 'reason': 'Confirmed',
                                         'prediction': right}])
        with tempfile.TemporaryDirectory() as d:
            final = annotate_agent(instance, paper, client, d, top_k=1)
            self.assertEqual(final['verdict'], 'warranted')
            self.assertEqual(len(client.calls), 4)
            trace = json.loads(next((Path(d) / 'agent').glob('*.json')).read_text())
            self.assertEqual(len(trace['attempts']), 2)


if __name__ == '__main__': unittest.main()
