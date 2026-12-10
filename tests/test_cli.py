import json
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from test_pipeline import fixtures

ROOT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def test_baseline_and_scoring_cli_with_synthetic_http_response(self):
        i, p, a = fixtures()
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                body = json.dumps({'choices': [{'message': {'content': json.dumps(a)}, 'finish_reason': 'stop'}]}).encode()
                self.send_response(200); self.end_headers(); self.wfile.write(body)
            def log_message(self, *args): pass
        server = HTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                (root/'paper.json').write_text(json.dumps(p))
                (root/'inputs.jsonl').write_text(json.dumps(i)+'\n')
                env = dict(os.environ, LLM_BASE_URL=f'http://127.0.0.1:{server.server_port}/v1', LLM_MODEL='SYNTHETIC_TEST_ONLY', LLM_API_KEY='')
                cmd = [sys.executable, str(ROOT/'run.py'), '--root', d, '--method', 'baseline', '--input', 'inputs.jsonl', '--output', 'raw.jsonl']
                result = subprocess.run(cmd, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads((root/'raw.jsonl').read_text()), a)
                second = subprocess.run(cmd, env=env, capture_output=True, text=True)
                self.assertNotEqual(second.returncode, 0)
                self.assertEqual(json.loads((root/'raw.jsonl').read_text()), a)
                gold = {'instance_id':i['instance_id'], 'method':'final', 'verdict':'warranted', 'supporting_eids':['b002'], 'annotator_id':'synthetic_a', 'reviewer_id':'synthetic_b', 'review_status':'agreed'}
                (root/'gold.jsonl').write_text(json.dumps(gold)+'\n')
                score = subprocess.run([sys.executable, str(ROOT/'scripts/score.py'), '--root', d, '--inputs', 'inputs.jsonl', '--gold', 'gold.jsonl', '--predictions', 'raw.jsonl', '--output', 'metrics.json'], capture_output=True, text=True)
                self.assertEqual(score.returncode, 0, score.stderr)
                self.assertEqual(json.loads((root/'metrics.json').read_text())['accuracy'], 1)
        finally:
            server.shutdown(); server.server_close(); worker.join()

    def test_dry_run_needs_no_model_and_writes_no_predictions(self):
        i, p, _ = fixtures()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root/'paper.json').write_text(json.dumps(p)); (root/'inputs.jsonl').write_text(json.dumps(i)+'\n')
            env = dict(os.environ, LLM_BASE_URL='', LLM_MODEL='', LLM_API_KEY='')
            r = subprocess.run([sys.executable, str(ROOT/'run.py'), '--root', d, '--method', 'baseline', '--input', 'inputs.jsonl', '--output', 'raw.jsonl', '--dry-run'], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse((root/'raw.jsonl').exists())
