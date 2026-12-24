# 05 · First webhook

This starts track 2. It uses the router from [track 1](../README.md#track-1-logging), but works without it.

## What you will build

Two programs: a backup script that says when it is done, and a receiver that logs it. This is how a cron job, a
build or a second machine talks to your bot.
Code: [examples/webhooks/05_first_webhook.py](../../../examples/webhooks/05_first_webhook.py), with both sides in
one script.

## Step 1: a token

Both sides need the same secret, so nobody else can send events. Make one:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Put it in the environment of both programs:

```bash
export WEBHOOK_TOKEN=...
```

## Step 2: receive

```python
from hungercore.webhook import WebhookServer

def onWebhook(event, data):
    print(event, data)

server = WebhookServer(port=8080, token=os.environ['WEBHOOK_TOKEN'], host='127.0.0.1')
server.addEndpoint('/backups', onWebhook)
asyncio.run(server.start())
```

`host='127.0.0.1'` accepts connections from this machine only. The default accepts them from everywhere, and plain HTTP
sends the token unencrypted. [07](07-going-https.md) covers other machines.

`start()` runs until you press Ctrl+C. The server then shuts down and Python shows a `KeyboardInterrupt`, which is normal. To
hide it, put `asyncio.run(...)` in a `try` with `except KeyboardInterrupt: pass`.

## Step 3: send

```python
from hungercore.webhook import WebhookClient

client = WebhookClient('http://127.0.0.1:8080/backups', os.environ['WEBHOOK_TOKEN'])
client.send('finished', world='survival', size_mb=812)
```

The first argument is the event. Everything after it arrives in `data`.

## Complete program

`receiver.py`:

```python
import asyncio
import os

from hungercore import MessageRouter
from hungercore.webhook import WebhookServer

router = MessageRouter(name='Receiver', Servers=[], log_path='logs')


def onWebhook(event, data):
    router.info('Backup {{event}}: {{world}}, {{size}} MB<reset>',
                event=event, world=data.get('world'), size=data.get('size_mb'))


server = WebhookServer(port=8080, token=os.environ['WEBHOOK_TOKEN'], host='127.0.0.1', logLevel='warning')
server.addEndpoint('/backups', onWebhook)
asyncio.run(server.start())
```

`backup.py`:

```python
import os
import shutil

import requests

from hungercore.webhook import WebhookClient

client = WebhookClient('http://127.0.0.1:8080/backups', os.environ['WEBHOOK_TOKEN'])

path = shutil.make_archive('survival', 'zip', 'worlds/survival')
try:
    client.send('finished', world='survival', size_mb=os.path.getsize(path) // 1024**2)
except requests.RequestException as error:
    print(f'backup is fine, but nobody was told: {error}')
```

## How it works

```
client.send('finished', world=...)
  │  POST /backups   x-webhook-token: ...   {"event": "finished", "world": "survival"}
  ▼
WebhookServer   token ok? ──► JSON object? ──► onWebhook('finished', data) ──► {"status": "ok"}
```

- `send()` returns the server's answer, or raises an error from `requests`: `ConnectionError` if nobody listens,
  `HTTPError` with status 401 for a wrong token. Nothing is retried, so decide what a missed event means for you.
- `data` comes from outside, even with a token. Use `data.get()` rather than `data['world']`, and pass its contents to the
  router as values, as in [03](../logging/03-templates-and-player-text.md).
- Any language can send the same request. The [reference](../../webhooks.md#without-a-hungercore-client) has it for `curl`.

## Next

[06 · Events and handlers](06-events-and-handlers.md): more than one kind of event.
