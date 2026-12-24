# Getting started

## Install

```bash
pip install hungercore
```

Python 3.9+. HungerCore is in development (`1.0-dev`): names can still change between
releases, so pin the version in anything you deploy.

```python
import hungercore

print(hungercore.__version__)
```

## What is in the package

```
hungercore
├── MessageRouter          one message to the terminal, a log file and your servers
├── webhook                WebhookServer, WebhookClient, async clients, HTTPS versions
├── email                  EmailManager, EmailClient, Email (through Cloudflare)
└── utils                  Snapshot, Buffer, convert, snapSchedule, snapDateTime, methods, clear
```

The parts do not depend on each other: use one, or all of them together as in the
[capstone tutorial](tutorials/operations/10-restart-service.md).

| Import | Guide |
| --- | --- |
| `from hungercore import MessageRouter` | [MessageRouter](messagerouter.md) |
| `from hungercore.webhook import WebhookServer, WebhookClient` | [Webhooks](webhooks.md) |
| `from hungercore.email import EmailManager, EmailClient` | [Email](email.md) |
| `from hungercore.utils import Snapshot, convert, snapSchedule` | [Utilities and errors](utilities-and-errors.md) |

## Your first script

```python
from hungercore import MessageRouter

router = MessageRouter(name='Bot', Servers=[], log_path='logs')

router.info('Started<reset>')
router.info('{{player}} joined<reset>', player='Alex')
router.warn('Only {{free}} GB of disk left<reset>', free=12)
```

The terminal shows colored lines with a time, and `logs/Bot_<date>.log` contains:

```text
[14:03:21] [INFO] Started
[14:03:21] [INFO] Alex joined
[14:03:21] [WARNING] Only 12 GB of disk left
```

## Working with servers

HungerCore does not talk to a panel or to Minecraft itself. Where it takes a server, it
uses a few methods of the object you pass:

| Used by | Needs |
| --- | --- |
| `MessageRouter(Servers=[...])` | `server.bridge.log(message, level=...)`, `server.bridge.broadcast(message, prefix)` |
| `Snapshot(server)` | `name`, `getRAM()`, `getCPU()`, `getNetworkIn()`, `getNetworkOut()`, `getUptime()`, optionally `getTPS()` and `getPlayers()` |

[CalagoAPI](https://github.com/HungerNet/CalagoAPI) servers with `calagoapi-minecraft`
have the bridge methods. `Snapshot` needs a
[small wrapper](utilities-and-errors.md#with-calagoapi) around them.

Next: [MessageRouter](messagerouter.md), or follow the [tutorials](tutorials/README.md).
