"""Single-call, non-streaming OpenAI-compatible Chat Completions transport."""
from dataclasses import dataclass
import json
import os
import time
from urllib import request, error, parse


@dataclass(frozen=True)
class LLMSettings:
    base_url: str
    model: str
    api_key: str = ''
    temperature: float | None = None
    max_output_tokens: int = 1500
    timeout_seconds: float = 120
    json_mode: bool = False
    reasoning_effort: str | None = None
    structured_output: bool = False

    @classmethod
    def from_env(cls):
        return cls(base_url=os.getenv('LLM_BASE_URL', ''), model=os.getenv('LLM_MODEL', ''),
                   api_key=os.getenv('LLM_API_KEY', ''))

    def public(self):
        return {'base_url': self.base_url, 'model': self.model, 'temperature': self.temperature,
                'max_output_tokens': self.max_output_tokens, 'timeout_seconds': self.timeout_seconds,
                'json_mode': self.json_mode, 'structured_output': self.structured_output, 'reasoning_effort': self.reasoning_effort, 'transport': 'chat/completions', 'automatic_retries': 0}


class ChatClient:
    def __init__(self, settings):
        self.settings = settings
        url = parse.urlsplit(settings.base_url)
        if url.scheme not in ('http', 'https') or not url.netloc or url.username or url.password or url.query or url.fragment:
            raise ValueError('LLM_BASE_URL must be an http(s) URL without credentials/query/fragment')
        if not settings.model.strip():
            raise ValueError('Set LLM_MODEL to the actual model ID')
        if settings.timeout_seconds <= 0 or settings.max_output_tokens <= 0:
            raise ValueError('Timeout and output token limit must be positive')

    def complete(self, messages, response_schema=None):
        s = self.settings
        payload = {'model': s.model, 'messages': messages, 'stream': False,
                   'max_tokens': s.max_output_tokens}
        if s.temperature is not None:
            payload['temperature'] = s.temperature
        if s.reasoning_effort is not None:
            payload['reasoning_effort'] = s.reasoning_effort
        if s.structured_output:
            if response_schema is None:
                raise ValueError('Structured output requires a response schema')
            payload['response_format'] = {'type': 'json_schema', 'json_schema': {
                'name': 'scientific_claim_prediction', 'strict': True, 'schema': response_schema}}
        elif s.json_mode:
            payload['response_format'] = {'type': 'json_object'}
        headers = {'Content-Type': 'application/json'}
        if s.api_key:
            headers['Authorization'] = 'Bearer ' + s.api_key
        req = request.Request(s.base_url.rstrip('/') + '/chat/completions',
                              data=json.dumps(payload, ensure_ascii=False).encode(), headers=headers)
        start = time.monotonic()
        try:
            with request.urlopen(req, timeout=s.timeout_seconds) as response:
                body = response.read().decode('utf-8')
        except error.HTTPError as exc:
            # Never log headers, API keys, or arbitrary server error bodies.
            raise RuntimeError(f'LLM HTTP {exc.code}; check endpoint, model, authentication and context limits') from None
        except (error.URLError, TimeoutError) as exc:
            raise RuntimeError(f'LLM transport failed ({type(exc).__name__})') from None
        elapsed = time.monotonic() - start
        obj = json.loads(body)
        choices = obj.get('choices') or []
        content = choices[0].get('message', {}).get('content') if choices else None
        if not isinstance(content, str):
            raise ValueError('Provider returned no text content')
        # Preserve provider response, including finish_reason and usage, in the stage log.
        return {'text': content, 'provider_response': obj, 'elapsed_seconds': elapsed,
                'finish_reason': choices[0].get('finish_reason'), 'usage': obj.get('usage', {})}
