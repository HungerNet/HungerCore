# 07 · Going HTTPS

This builds on [06](06-events-and-handlers.md): you have a receiver that works on one machine.

## What you will build

The same receiver, reachable over the internet without showing the token to anyone on the way.
Code: [examples/webhooks/07_https.py](../../../examples/webhooks/07_https.py).

## Step 1: a certificate

For a server with a domain, get one from [Let's Encrypt](https://letsencrypt.org/), for example with certbot. To try
things out, make a self-signed one:

```bash
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -keyout key.pem -out cert.pem -subj '/CN=localhost' -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1'
```

## Step 2: the server

```python
from hungercore.webhook import HTTPSWebhookServer

server = HTTPSWebhookServer(
    port=8443, token=token,
    certFile='cert.pem',        # Let's Encrypt: /etc/letsencrypt/live/example.com/fullchain.pem
    keyFile='key.pem',          # Let's Encrypt: /etc/letsencrypt/live/example.com/privkey.pem
)
```

Everything else is the same: `addEndpoint()`, `addHandler()`, `start()`. If the files are missing or do not belong together,
this line fails, not a server that is already in use.

## Step 3: the client

```python
from hungercore.webhook import HTTPSWebhookClient

HTTPSWebhookClient('https://example.com:8443/events', token).send('join', player='Alex')

# self-signed: say which certificate to trust
HTTPSWebhookClient('https://localhost:8443/events', token, caFile='cert.pem').send('join', player='Alex')
```

There is no option to skip the check. Without it, anyone between the two machines could pose as the server and collect the
token.

## Complete program

`receiver.py`:

```python
import asyncio
import os

from hungercore import MessageRouter
from hungercore.webhook import HTTPSWebhookServer

router = MessageRouter(name='Events', Servers=[], log_path='logs')

server = HTTPSWebhookServer(
    port=8443,
    token=os.environ['WEBHOOK_TOKEN'],
    certFile=os.environ.get('CERT_FILE', 'cert.pem'),
    keyFile=os.environ.get('KEY_FILE', 'key.pem'),
    logLevel='warning',
)
server.addEndpoint('/events', lambda event, data: router.info('Webhook: {{event}}<reset>', event=event))
asyncio.run(server.start())
```

`sender.py`:

```python
import os

import requests

from hungercore.webhook import HTTPSWebhookClient

client = HTTPSWebhookClient(
    os.environ.get('WEBHOOK_URL', 'https://localhost:8443/events'),
    os.environ['WEBHOOK_TOKEN'],
    caFile=os.environ.get('CA_FILE'),             # cert.pem for a self-signed certificate
)
try:
    client.send('join', player='Alex')
except requests.exceptions.SSLError as error:     # before ConnectionError, which includes it
    print(f'the certificate is not trusted: {error}')
except requests.ConnectionError:
    print('the receiver is not running')
```

## How it works

- The certificate is read when the server starts. After a renewal, restart the receiver, for example with certbot's
  `--deploy-hook`.
- If nginx or another reverse proxy already handles HTTPS on the machine, leave it to that: use a plain `WebhookServer` with
  `host='127.0.0.1'` behind it. The [reference](../../webhooks.md#behind-a-reverse-proxy) has the configuration.
- Clients do not follow redirects, because the token could end up at another host. Use the final URL.
- To serve programs on the machine and outside at once, run both servers with
  `asyncio.gather(http.start(), https.start())`.

## Next

Track 3: [08 · Monitoring](../operations/08-monitoring.md).
