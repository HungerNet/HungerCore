# HungerCore

HungerNet's core Python library: logging, webhooks, email and small tools for programs that
run next to game servers.

```python
from hungercore import MessageRouter

router = MessageRouter(name='Bot', Servers=[server], log_path='logs')

router.info('{{player}} joined<reset>', player='Alex')                  # terminal and log file
router.broadcast('<gold>Restart in {{minutes}} minutes', minutes=5)     # in-game chat
```

## Installation

```bash
pip install hungercore
```

Python 3.9+.

## Features

| Area | What you can do |
| --- | --- |
| **[Logging](docs/messagerouter.md)** | One message to the terminal, daily log files, server logs and in-game chat, with the right colors for each. Your own levels, templates, a buffer |
| **[Webhooks](docs/webhooks.md)** | Receive and send events between programs, over HTTP or HTTPS, with async or normal functions |
| **[Email](docs/email.md)** | Send through Cloudflare, with HTML templates that escape their values |
| **[Utilities](docs/utilities-and-errors.md)** | Snapshots and averages of server resources, round restart times, unit conversion, helpers for renamed methods |

Servers come from another library, such as
[CalagoAPI](https://github.com/HungerNet/CalagoAPI) with `calagoapi-minecraft`. HungerCore only
needs [a few methods](docs/getting-started.md#working-with-servers) of them.

## Quick tour

### Logging player text

`MessageRouter` messages are templates. Pass anything a player can control as a value, not as part of the message, so tokens inside it are never resolved and terminal escape codes in it are shown instead of run:

```python
router.info('{{player}}: {{message}}', player=name, message=text)  # safe
router.info(f'{name}: {text}')                                     # resolves tokens the player typed, passes on escape codes
```

### Webhooks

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

```python
from hungercore.webhook import AsyncHTTPSWebhookClient, HTTPSWebhookClient

HTTPSWebhookClient('https://example.com:8443/webhook', token).send('restart', reason='update')
await AsyncHTTPSWebhookClient('https://example.com:8443/webhook', token).send('restart', reason='update')
```

`WebhookServer` and `WebhookClient` use plain HTTP, which sends the token unencrypted. Use them only on a trusted network or behind a reverse proxy that handles HTTPS.

### Email

```python
from hungercore.email import EmailClient, EmailManager

manager = EmailManager(api_token='...', account_id='...')
alerts = EmailClient('HungerNet Alerts', 'alerts@example.com', manager)
alerts.send('Disk almost full', text='Survival has 2 GB left.', to='admin@example.com')
```

### Snapshots and schedules

```python
from hungercore.utils import Snapshot, snapSchedule

snapshot = Snapshot(server, duration=10, drop_outliers=2)      # average of 10 seconds
print(snapshot.cpu, snapshot.ram)

schedule = snapSchedule(minimumMinutes=5, snapMinutes=(0, 30))
print(f'Restart at {schedule["formatted"]}')                   # Restart at 02:30 PM
```

## Documentation

- **[Tutorials](docs/tutorials/README.md)**: 10 tutorials in three tracks (logging, webhooks, running servers)
- **[Reference guides](docs/README.md)**: one page per area
- [Architecture](docs/architecture.md) (contributors)
- Examples: [examples/](examples/README.md)

## Development

```bash
pip install -e '.[test]'
python -m pytest
```

The tests run offline. They also run every script in `examples/` and check the documentation's links and code blocks.

## License

GPL-3.0. See [LICENSE](LICENSE).
