# HungerCore
HungerNet's core Python library.

## Installation

```bash
pip install hungercore
```


## Logging player text

`MessageRouter` messages are templates. Pass anything a player can control as a value, not as part of the message, so tokens inside it are never resolved and terminal escape codes in it are shown instead of run:

```python
router.info('{{player}}: {{message}}', player=name, message=text)  # safe
router.info(f'{name}: {text}')                                     # resolves tokens the player typed, passes on escape codes
```

## Webhooks

`WebhookServer` and `WebhookClient` use plain HTTP, which sends the token unencrypted. Use them only on a trusted network or behind a reverse proxy that handles HTTPS.

`HTTPSWebhookServer` works the same way and also takes a certificate:

```python
from hungercore.webhook import HTTPSWebhookServer

server = HTTPSWebhookServer(
    port=8443,
    token=token,
    certFile='/etc/letsencrypt/live/example.com/fullchain.pem',
    keyFile='/etc/letsencrypt/live/example.com/privkey.pem',
)
server.addEndpoint('/webhook', onWebhook)    # onWebhook(event, data)
server.addHandler('restart', onRestart)      # onRestart(data)
await server.start()
```

Restart the server after renewing the certificate. Both servers can run side by side on different ports with `asyncio.gather(http.start(), https.start())`.

```python
from hungercore.webhook import AsyncHTTPSWebhookClient, HTTPSWebhookClient

HTTPSWebhookClient('https://example.com:8443/webhook', token).send('restart', reason='update')
await AsyncHTTPSWebhookClient('https://example.com:8443/webhook', token).send('restart', reason='update')
```

The HTTPS clients refuse `http://` URLs and always verify the certificate. For a self-signed certificate, pass it as `caFile='cert.pem'`.

Handlers can be `async` or normal functions. Normal functions run in a thread, so they can take their time without holding up anything else in the same event loop. Use an `async` handler for anything that belongs to that loop, such as discord.py calls.

Clients get 15 seconds to send a request, then the connection is closed.

## License

GPL-3.0. See [LICENSE](LICENSE).
