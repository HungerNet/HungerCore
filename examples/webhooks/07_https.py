'''
Example 7: webhooks over HTTPS.

    python examples/webhooks/07_https.py

Uses the certificate in CERT_FILE and KEY_FILE. Without them it makes a throwaway one
for localhost, which needs `pip install trustme`. PORT changes the port, 8443 by default.

What you will see:
    - HTTPSWebhookServer and AsyncHTTPSWebhookClient
    - a client that does not trust the certificate refusing to send its token
    - a client refusing an http:// URL
'''
import asyncio
import os
import tempfile
from pathlib import Path

import requests

from hungercore.webhook import AsyncHTTPSWebhookClient, HTTPSWebhookClient, HTTPSWebhookServer

PORT = int(os.environ.get('PORT', 8443))
TOKEN = 'change-me'
URL = f'https://localhost:{PORT}/events'


def certificate():
    '''Returns the paths of (certificate, key, certificate the client should trust).'''
    if 'CERT_FILE' in os.environ:
        return os.environ['CERT_FILE'], os.environ['KEY_FILE'], os.environ['CERT_FILE']

    import trustme
    folder = Path(tempfile.mkdtemp())
    ca = trustme.CA()
    cert = ca.issue_cert('localhost')
    ca.cert_pem.write_to_path(folder / 'ca.pem')
    cert.cert_chain_pems[0].write_to_path(folder / 'cert.pem')
    cert.private_key_pem.write_to_path(folder / 'key.pem')
    return folder / 'cert.pem', folder / 'key.pem', folder / 'ca.pem'


async def main():
    certFile, keyFile, caFile = certificate()
    server = HTTPSWebhookServer(
        port=PORT, token=TOKEN, certFile=str(certFile), keyFile=str(keyFile),
        host='127.0.0.1', logLevel='critical',
    )
    server.addEndpoint('/events', lambda event, data: print(f'received {event!r} over HTTPS'))
    running = asyncio.create_task(server.start())

    client = AsyncHTTPSWebhookClient(URL, TOKEN, caFile=str(caFile))
    for _ in range(50):
        try:
            print(await client.send('restart', reason='update'))
            break
        except requests.exceptions.SSLError:
            raise                             # also a ConnectionError, but waiting does not help
        except requests.ConnectionError:
            await asyncio.sleep(0.1)

    try:
        await AsyncHTTPSWebhookClient(URL, TOKEN).send('restart')
    except requests.exceptions.SSLError:
        print('without caFile the certificate is not trusted, nothing was sent')

    try:
        HTTPSWebhookClient(f'http://localhost:{PORT}/events', TOKEN)
    except ValueError as error:
        print(f'plain http: {error}')

    await server.stop()
    await running


asyncio.run(main())
