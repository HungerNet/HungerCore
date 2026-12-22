import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import requests
from fastapi.testclient import TestClient

from hungercore.webhook import AsyncWebhookClient, WebhookClient, WebhookServer

AUTH = {'x-webhook-token': 'secret'}


@pytest.fixture
def server():
    return WebhookServer(port=0, token='secret')


@pytest.fixture
def client(server):
    return TestClient(server.app)


@pytest.mark.parametrize('token', ['', None])
def test_missing_token_is_refused(token):
    with pytest.raises(ValueError):
        WebhookServer(port=0, token=token)


@pytest.mark.parametrize('headers', [{}, {'x-webhook-token': ''}, {'x-webhook-token': 'wrong'}, {'x-webhook-token': b'\xe9'}])
def test_unauthorized_requests_are_rejected(server, client, headers):
    calls = []
    server.addEndpoint('/hook', lambda event, data: calls.append(event))

    assert client.post('/hook', json={'event': 'x'}, headers=headers).status_code == 401
    assert calls == []


def test_clearing_the_token_fails_closed(server, client):
    server.addEndpoint('/hook', lambda event, data: None)
    server.token = ''

    assert client.post('/hook', json={}, headers={'x-webhook-token': ''}).status_code == 401


@pytest.mark.parametrize('body', ['{', '[1]', '"text"', '{"event": 5}', b'\xff'])
def test_malformed_bodies_are_client_errors(server, client, body):
    server.addEndpoint('/hook', lambda event, data: None)

    assert client.post('/hook', content=body, headers=AUTH).status_code == 400


def test_sync_and_async_handlers_run(server, client):
    calls = []

    async def endpoint(event, data):
        calls.append(('endpoint', event, data['value']))

    server.addEndpoint('/hook', endpoint)
    server.addHandler('Started', lambda data: calls.append(('event', data['value'])))

    assert client.post('/hook', json={'event': 'STARTED', 'value': 1}, headers=AUTH).json() == {'status': 'ok'}
    assert calls == [('endpoint', 'started', 1), ('event', 1)]


def test_adding_an_endpoint_again_replaces_its_handler(server, client):
    calls = []
    server.addEndpoint('/hook', lambda event, data: calls.append('old'))
    server.addEndpoint('/hook', lambda event, data: calls.append('new'))
    client.post('/hook', json={}, headers=AUTH)

    assert calls == ['new']


@pytest.mark.parametrize('path', ['/docs', '/redoc', '/openapi.json'])
def test_api_docs_are_not_public(client, path):
    assert client.get(path).status_code == 404


@pytest.fixture
def listen(monkeypatch):
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('no_proxy', '127.0.0.1')
    servers = []

    def start(status, headers=()):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(self.headers.get('x-webhook-token'))
                self.rfile.read(int(self.headers.get('content-length', 0)))
                self.send_response(status)
                for name, value in headers:
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(b'{"status": "ok"}')

            do_GET = do_POST

            def log_message(self, *args):
                pass

        httpd = HTTPServer(('127.0.0.1', 0), Handler)
        servers.append(httpd)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return f'http://127.0.0.1:{httpd.server_port}/', received

    yield start
    for httpd in servers:
        httpd.shutdown()
        httpd.server_close()


def test_clients_send_the_token(listen):
    url, received = listen(200)

    assert WebhookClient(url, 'secret').send('x') == {'status': 'ok'}
    assert asyncio.run(AsyncWebhookClient(url, 'secret').send('x')) == {'status': 'ok'}
    assert received == ['secret', 'secret']


@pytest.mark.parametrize('status', [302, 307])
def test_token_is_not_sent_to_a_redirect_target(listen, status):
    target, received = listen(200)
    url, _ = listen(status, [('Location', target)])

    with pytest.raises(requests.HTTPError, match='redirected'):
        WebhookClient(url, 'secret').send('x')
    assert received == []
