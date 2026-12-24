# Webhooks

A `WebhookServer` receives events over HTTP and passes them to your functions. A
`WebhookClient` sends them. Both know a shared token.

```python
import asyncio
from hungercore.webhook import WebhookServer

def onWebhook(event, data):
    print(event, data)

def onRestart(data):
    print(f'restart because of {data["reason"]}')

server = WebhookServer(port=8080, token='a long random string', host='127.0.0.1')
server.addEndpoint('/webhook', onWebhook)
server.addHandler('restart', onRestart)
asyncio.run(server.start())
```

```python
from hungercore.webhook import WebhookClient

client = WebhookClient('http://127.0.0.1:8080/webhook', 'a long random string')
client.send('restart', reason='update')       # {'status': 'ok'}
```

Create a token with `python -c "import secrets; print(secrets.token_hex(32))"`.

## Which one to use

| | Plain HTTP | HTTPS |
| --- | --- | --- |
| Server | `WebhookServer` | `HTTPSWebhookServer` |
| Client | `WebhookClient` | `HTTPSWebhookClient` |
| Client, asyncio | `AsyncWebhookClient` | `AsyncHTTPSWebhookClient` |

Plain HTTP sends the token unencrypted. Use it only on one machine, on a trusted network, or
behind a reverse proxy that handles HTTPS.

## Server

| Argument | Default | Description |
| --- | --- | --- |
| `port` | required | Port to listen on. |
| `token` | required | Shared token. An empty one raises `ValueError`. |
| `host` | `'0.0.0.0'` | Address to listen on. The default is every network interface; use `'127.0.0.1'` for programs on the same machine or a local reverse proxy. |
| `logLevel` | `'info'` | uvicorn log level. `'warning'` hides the line per request. |

| Method | Description |
| --- | --- |
| `addEndpoint(path, handler)` | Accept requests on `path` and call `handler(event, data)` for each. Adding a path again replaces its handler. |
| `addHandler(event, handler)` | Call `handler(data)` for this event, on every endpoint, after the endpoint's own handler. One handler per event. |
| `await start()` | Run until stopped. |
| `await stop()` | Ask the server to stop. It has stopped when `start()` returns. |

- `event` is in lower case, and `addHandler()` ignores case. `data` is the whole JSON object,
  including `event` as it was sent.
- **Handlers only run for requests to an endpoint.** With `addHandler()` alone, every request gets
  a 404.
- Events without a handler are accepted too. Only the endpoint's handler runs.
- Ctrl+C stops the server, then raises `KeyboardInterrupt` as usual.
- If the port is taken, `start()` ends the program (`SystemExit`).

### Next to other asyncio code

`start()` runs until the server stops, so give it a task:

```python
async def main():
    running = asyncio.create_task(server.start())
    ...
    await server.stop()
    await running
```

In a discord.py bot, create the task in `setup_hook()` and keep a reference to it:

```python
class Bot(commands.Bot):
    async def setup_hook(self):
        self.webhooks = asyncio.create_task(server.start())
```

Several servers run side by side with `asyncio.gather(http.start(), https.start())`.

## Handlers

Handlers can be `async` or normal functions.

| | Runs | Use it for |
| --- | --- | --- |
| `async def` | on the event loop | anything that belongs to the loop, such as discord.py calls, queues and tasks. Must not block. |
| `def` | in a thread | blocking work: files, `requests`, CalagoAPI's sync `Panel`. Must not touch asyncio objects. |

- **The sender waits for your handlers.** The answer is sent when they are done, and clients give
  up after 5 seconds by default. Start longer work in a task or thread and return, as in
  [tutorial 06](tutorials/webhooks/06-events-and-handlers.md).
- Normal handlers can run at the same time as each other. Protect shared state with a
  `threading.Lock`.
- An exception in a handler is logged by the server, and the sender gets status 500.

## Clients

```python
WebhookClient(url, token, timeout=5)
HTTPSWebhookClient(url, token, timeout=5, caFile=None)
```

`send(event, **values)` posts `{"event": event, **values}` and returns the server's answer. The
values must work as JSON. The async clients are the same with `await`:

```python
await AsyncWebhookClient(url, token).send('restart', reason='update')
```

Errors are those of `requests`:

| Exception | When |
| --- | --- |
| `requests.ConnectionError` | the server cannot be reached |
| `requests.exceptions.SSLError` | the certificate is not trusted (also a `ConnectionError`) |
| `requests.Timeout` | no answer within `timeout` seconds. The handlers may still be running. |
| `requests.HTTPError` | an error status, see below, or a redirect |

`requests.RequestException` catches all of them. Nothing is retried. Redirects are not followed,
because that could hand the token to another host: use the final URL.

## HTTPS

`HTTPSWebhookServer` works the same way and also takes a certificate:

```python
from hungercore.webhook import HTTPSWebhookServer

server = HTTPSWebhookServer(
    port=8443,
    token=token,
    certFile='/etc/letsencrypt/live/example.com/fullchain.pem',
    keyFile='/etc/letsencrypt/live/example.com/privkey.pem',
)
```

| Argument | Description |
| --- | --- |
| `certFile` | PEM certificate with any intermediates, e.g. `fullchain.pem` |
| `keyFile` | PEM private key. Not needed if `certFile` contains it. |
| `keyPassword` | password of the key, if it is encrypted |

A missing file, a key that does not match or a wrong password raises an error right away, not
in `start()`. The certificate is read when the server starts, so restart it after a renewal. TLS 1.2
and 1.3 are supported.

The HTTPS clients refuse `http://` URLs and always verify the certificate. For a self-signed
certificate or a private CA, pass it as `caFile='cert.pem'`.

### Behind a reverse proxy

If nginx already handles HTTPS on the machine, use a plain `WebhookServer` with
`host='127.0.0.1'`:

```nginx
location /webhook {
    proxy_pass http://127.0.0.1:8080;
}
```

Clients then use `HTTPSWebhookClient('https://example.com/webhook', token)`.

## Without a HungerCore client

Any program can send a webhook: a POST with a JSON object and the token in the
`x-webhook-token` header.

```bash
curl -X POST https://example.com:8443/webhook -H 'x-webhook-token: your token' -d '{"event": "restart", "reason": "update"}'
```

Services that cannot set that header, such as GitHub's webhooks, cannot send to a
`WebhookServer` directly.

| Status | Meaning |
| --- | --- |
| 200 | `{"status": "ok"}`, the handlers are done |
| 400 | the body is not a JSON object, or `event` is not a string |
| 401 | the token is missing or wrong |
| 404 | no endpoint has this path |
| 408 | the body did not arrive within 15 seconds |
| 500 | a handler raised an exception |

Clients get 15 seconds to send a request, then the connection is closed. Handlers may take longer.
