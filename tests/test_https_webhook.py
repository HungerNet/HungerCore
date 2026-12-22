import asyncio
import socket
import ssl

import pytest
import requests
import trustme
from cryptography.hazmat.primitives import serialization

from hungercore.webhook import (
    AsyncHTTPSWebhookClient,
    HTTPSWebhookClient,
    HTTPSWebhookServer,
    WebhookClient,
    WebhookServer,
)


@pytest.fixture(scope='module')
def certs(tmp_path_factory):
    path = tmp_path_factory.mktemp('certs')
    ca = trustme.CA()
    ca.cert_pem.write_to_path(path / 'ca.pem')
    for name in ('server', 'other'):
        cert = ca.issue_cert('127.0.0.1')
        cert.private_key_pem.write_to_path(path / f'{name}.key')
        cert.cert_chain_pems[0].write_to_path(path / f'{name}.pem')

    key = serialization.load_pem_private_key((path / 'server.key').read_bytes(), None)
    (path / 'encrypted.key').write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(b'password'),
    ))
    return path


@pytest.fixture(autouse=True)
def noProxy(monkeypatch):
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('no_proxy', '127.0.0.1')
    monkeypatch.delenv('REQUESTS_CA_BUNDLE', raising=False)
    monkeypatch.delenv('CURL_CA_BUNDLE', raising=False)


def freePort():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def runWith(servers, scenario):
    '''Start the servers together, run the scenario, then stop them.'''
    async def run():
        tasks = [asyncio.create_task(server.start()) for server in servers]
        try:
            for _ in range(500):
                if all(server._server and server._server.started for server in servers):
                    break
                await asyncio.sleep(0.01)
            return await scenario()
        finally:
            for server in servers:
                await server.stop()
            await asyncio.gather(*tasks)

    return asyncio.run(asyncio.wait_for(run(), 20))


@pytest.fixture
def server(certs):
    server = HTTPSWebhookServer(
        port=freePort(),
        token='secret',
        certFile=str(certs / 'server.pem'),
        keyFile=str(certs / 'server.key'),
        host='127.0.0.1',
    )
    server.received = []
    server.addEndpoint('/hook', lambda event, data: server.received.append((event, data.get('value'))))
    server.url = f'https://127.0.0.1:{server.port}/hook'
    return server


def test_sync_and_async_clients_reach_the_server(server, certs):
    async def scenario():
        ca = str(certs / 'ca.pem')
        await asyncio.to_thread(HTTPSWebhookClient(server.url, 'secret', caFile=ca).send, 'Sync', value=1)
        await AsyncHTTPSWebhookClient(server.url, 'secret', caFile=ca).send('Async', value=2)

    runWith([server], scenario)
    assert server.received == [('sync', 1), ('async', 2)]


def test_wrong_token_is_rejected(server, certs):
    async def scenario():
        with pytest.raises(requests.HTTPError, match='401'):
            await AsyncHTTPSWebhookClient(server.url, 'wrong', caFile=str(certs / 'ca.pem')).send('x')

    runWith([server], scenario)
    assert server.received == []


def test_untrusted_certificate_is_refused(server):
    async def scenario():
        with pytest.raises(requests.exceptions.SSLError):
            await AsyncHTTPSWebhookClient(server.url, 'secret').send('x')

    runWith([server], scenario)
    assert server.received == []


def test_old_tls_versions_are_refused(server):
    def connect(version):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        context.set_ciphers('ALL:@SECLEVEL=0')
        context.minimum_version = context.maximum_version = version
        with socket.create_connection(('127.0.0.1', server.port), timeout=5) as sock:
            with context.wrap_socket(sock) as tls:
                return tls.version()

    async def scenario():
        assert await asyncio.to_thread(connect, ssl.TLSVersion.TLSv1_2) == 'TLSv1.2'
        assert await asyncio.to_thread(connect, ssl.TLSVersion.TLSv1_3) == 'TLSv1.3'
        with pytest.raises((ssl.SSLError, OSError)):
            await asyncio.to_thread(connect, ssl.TLSVersion.TLSv1_1)

    runWith([server], scenario)


def test_http_and_https_servers_run_side_by_side(server, certs):
    plain = WebhookServer(port=freePort(), token='plain', host='127.0.0.1')
    received = []
    plain.addEndpoint('/hook', lambda event, data: received.append(event))

    async def scenario():
        url = f'http://127.0.0.1:{plain.port}/hook'
        await asyncio.to_thread(WebhookClient(url, 'plain').send, 'http')
        await AsyncHTTPSWebhookClient(server.url, 'secret', caFile=str(certs / 'ca.pem')).send('https')

    runWith([plain, server], scenario)
    assert received == ['http']
    assert server.received == [('https', None)]


def test_encrypted_key_needs_its_password(certs):
    files = {'certFile': str(certs / 'server.pem'), 'keyFile': str(certs / 'encrypted.key')}

    HTTPSWebhookServer(port=0, token='secret', keyPassword='password', **files)
    for password in (None, 'wrong'):
        with pytest.raises(ssl.SSLError):
            HTTPSWebhookServer(port=0, token='secret', keyPassword=password, **files)


def test_bad_certificates_are_refused_up_front(certs):
    with pytest.raises(FileNotFoundError):
        HTTPSWebhookServer(port=0, token='secret', certFile=str(certs / 'missing.pem'))
    with pytest.raises(ssl.SSLError):
        HTTPSWebhookServer(
            port=0, token='secret', certFile=str(certs / 'server.pem'), keyFile=str(certs / 'other.key'),
        )


def test_missing_token_is_refused(certs):
    with pytest.raises(ValueError):
        HTTPSWebhookServer(
            port=0, token='', certFile=str(certs / 'server.pem'), keyFile=str(certs / 'server.key'),
        )


@pytest.mark.parametrize('client', [HTTPSWebhookClient, AsyncHTTPSWebhookClient])
def test_clients_refuse_plain_http(client):
    with pytest.raises(ValueError):
        client('http://127.0.0.1/hook', 'secret')

    webhook = client('https://127.0.0.1/hook', 'secret')
    webhook.url = 'http://127.0.0.1/hook'
    with pytest.raises(ValueError):
        webhook._send({})
