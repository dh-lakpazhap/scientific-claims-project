import json
from pathlib import Path
import tempfile
import unittest
from test_pipeline import fixtures, FakeClient
from src.verification import verify_claim
from src.llm_client import ChatClient, LLMSettings
from unittest.mock import patch


class StructuredTests(unittest.TestCase):
    def test_schema_binds_ids_and_task_is_after_article(self):
        i, p, a = fixtures()
        class SchemaClient(FakeClient):
            def complete(self, messages, response_schema=None):
                self.schema = response_schema
                return super().complete(messages)
        client = SchemaClient(a)
        client.settings = LLMSettings(base_url='http://localhost/v1', model='TEST', structured_output=True)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(verify_claim(i, p, ['b002'], client, d), a)
            self.assertEqual(client.schema['properties']['instance_id']['enum'], ['synthetic_1'])
            self.assertEqual(client.schema['properties']['predicted_eids']['items']['enum'], ['b002'])
            payload = json.loads(client.calls[0][1]['content'])
            self.assertEqual(list(payload)[0], 'article_blocks')
            self.assertEqual(list(payload)[-1], 'response_instructions')
            self.assertNotIn('PRIVATE_ORIGIN_LOCATOR', json.dumps(payload))
            self.assertEqual(len(client.calls), 1)

    def test_transport_uses_json_schema_without_repair(self):
        schema = {'type':'object', 'properties':{'x':{'type':'integer'}}, 'required':['x'], 'additionalProperties':False}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b'{"choices":[{"message":{"content":"{\\"x\\":1}"},"finish_reason":"stop"}]}'
        client = ChatClient(LLMSettings(base_url='http://localhost/v1', model='TEST', structured_output=True))
        with patch('src.llm_client.request.urlopen', return_value=Response()) as transport:
            response = client.complete([{'role':'user','content':'test'}], response_schema=schema)
            body = json.loads(transport.call_args.args[0].data)
            self.assertEqual(body['response_format']['type'], 'json_schema')
            self.assertEqual(body['response_format']['json_schema']['schema'], schema)
            self.assertTrue(body['response_format']['json_schema']['strict'])
            self.assertEqual(response['text'], '{"x":1}')
            self.assertEqual(transport.call_count, 1)
