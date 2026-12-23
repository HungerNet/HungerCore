import asyncio
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import requests
from fastapi.testclient import TestClient

from hungercore.webhook import server as server_module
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


def freePort():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.fixture
def running(monkeypatch):
    '''A real server on its own event loop, with a short request timeout.'''
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('no_proxy', '127.0.0.1')
    monkeypatch.setattr(server_module, 'REQUEST_TIMEOUT', 1)
    server = WebhookServer(port=freePort(), token='secret', host='127.0.0.1', logLevel='critical')
    thread = threading.Thread(target=lambda: asyncio.run(server.start()), daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not (server._server and server._server.started) and time.monotonic() < deadline:
        time.sleep(0.02)
    yield server
    server._server.should_exit = True
    thread.join(10)


def test_a_normal_handler_does_not_block_other_requests(running):
    release = threading.Event()
    running.addEndpoint('/hook', lambda event, data: None)
    running.addHandler('slow', lambda data: release.wait(10))
    url = f'http://127.0.0.1:{running.port}/hook'

    slow = threading.Thread(target=WebhookClient(url, 'secret', timeout=20).send, args=('slow',))
    slow.start()
    try:
        assert WebhookClient(url, 'secret', timeout=5).send('fast') == {'status': 'ok'}
        assert slow.is_alive()
    finally:
        release.set()
        slow.join(10)


def test_a_normal_function_may_return_a_coroutine(server, client):
    calls = []

    async def handler(data):
        calls.append(asyncio.get_running_loop() is not None)

    server.addEndpoint('/hook', lambda event, data: handler(data))
    assert client.post('/hook', json={}, headers=AUTH).status_code == 200
    assert calls == [True]


def request(headers='', body=''):
    return f'POST /hook HTTP/1.1\r\nHost: x\r\n{headers}\r\n{body}'.encode()


def readAll(sock):
    data = b''
    try:
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                return data
            data += chunk
    except ConnectionResetError:
        return data


@pytest.mark.parametrize('sent, answer', [
    (b'', b''),
    (b'POST /hook HTTP/1.1\r\nHost:', b''),
    (request('Content-Length: 50\r\n', '{'), b' 401 '),
    (request('x-webhook-token: secret\r\nContent-Length: 50\r\n', '{'), b' 408 '),
    # a complete request first, then half of another
    (request('Content-Length: 0\r\n') + b'POST /hook HT', b' 401 '),
])
def test_unfinished_requests_are_closed(running, sent, answer):
    running.addEndpoint('/hook', lambda event, data: None)
    with socket.create_connection(('127.0.0.1', running.port), timeout=9) as sock:
        sock.sendall(sent)
        assert answer in readAll(sock)   # raises if the server keeps it open


def test_dripping_bytes_do_not_extend_the_time(running):
    with socket.create_connection(('127.0.0.1', running.port), timeout=5) as sock:
        started = time.monotonic()
        with pytest.raises(OSError):
            while time.monotonic() - started < 8:
                sock.sendall(b'P')
                time.sleep(0.1)
        assert time.monotonic() - started < 8


def test_a_handler_may_take_longer_than_the_request_timeout(running):
    async def handler(event, data):
        await asyncio.sleep(1.5)

    running.addEndpoint('/hook', handler)
    assert WebhookClient(f'http://127.0.0.1:{running.port}/hook', 'secret', timeout=10).send('x') == {'status': 'ok'}


def test_a_connection_can_be_used_again(running):
    running.addEndpoint('/hook', lambda event, data: None)
    with requests.Session() as session:
        for _ in range(4):
            assert session.post(f'http://127.0.0.1:{running.port}/hook', json={}, headers=AUTH, timeout=5).ok
            time.sleep(0.5)
