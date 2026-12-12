"""OpenAI-compatible HTTP client (stdlib urllib) - ported unchanged in
behavior from practical-llm-probe: 503-while-loading raises honestly, retry
transport errors only, never a read timeout."""

import json
import time
import urllib.error
import urllib.request


class Client:
    def __init__(self, port, host='127.0.0.1'):
        self.base = 'http://%s:%d' % (host, port)

    def get(self, path, timeout=10):
        req = urllib.request.Request(self.base + path)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))

    def chat(self, payload, timeout=900, retries=2, retry_delay=3):
        data = json.dumps(payload).encode('utf-8')
        last = None
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(
                    self.base + '/v1/chat/completions', data=data,
                    headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError:
                raise
            except urllib.error.URLError as e:
                last = e
                if attempt < retries:
                    time.sleep(retry_delay)
        raise last if isinstance(last, Exception) else RuntimeError('request failed')


def message_of(resp):
    return (resp.get('choices') or [{}])[0].get('message') or {}


def content_of(resp):
    return message_of(resp).get('content') or ''


def reasoning_of(resp):
    return len(message_of(resp).get('reasoning_content') or '')


def tool_calls_of(resp):
    out = []
    for tc in message_of(resp).get('tool_calls') or []:
        fn = tc.get('function') or {}
        out.append({'id': tc.get('id') or 'call_probe',
                    'name': fn.get('name') or '',
                    'arguments': fn.get('arguments')})
    return out


def finish_of(resp):
    return (resp.get('choices') or [{}])[0].get('finish_reason')


def usage_of(resp):
    u = resp.get('usage') or {}
    return {'completion_tokens': u.get('completion_tokens'),
            'prompt_tokens': u.get('prompt_tokens')}
