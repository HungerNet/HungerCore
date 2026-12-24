# 04 · Logging to servers

This builds on [03](03-templates-and-player-text.md): you know maps and values. You need a Minecraft server with
[HungerBridge](https://modrinth.com/project/hungerbridge), reached through `calagoapi-minecraft`. The example runs
without one.

## What you will build

An `alert` level that reaches everybody at once: your terminal, the log file, the server log and the players.
Code: [examples/logging/04_logging_to_servers.py](../../../examples/logging/04_logging_to_servers.py).

## Step 1: give the router its servers

```bash
pip install calagoapi calagoapi-minecraft
```

```python
from calagoapi import Panel
from calagoapi.extensions import enable
from mapres import maps

from hungercore import MessageRouter

enable('minecraft', config={'bridge_token_id': 'calagoapi', 'bridge_token_secret': '9f2c...'})
panel = Panel(url='https://panel.example.com', api_key='c7sp_...')
server = panel.minecraft.getServer('abc123', bridge_url='http://10.0.0.5:1913')

router = MessageRouter(
    name='Bot', Servers=[server], log_path='logs',
    destination_maps=[maps.strip_colors],
)
```

`destination_maps` controls the colors in server logs. The default is terminal colors, which show up as
`[92m` in log viewers that do not know them, so this removes them.

## Step 2: write to the server log

```python
router.destination('Backup of {{count}} worlds finished', count=3)
```

## Step 3: talk to the players

```python
router.broadcast('<gold>Restart in {{minutes}} minutes', minutes=5)      # [Bot] Restart in 5 minutes
router.broadcast('<gold>Vote for us!', prefix='')                        # Vote for us!
```

`<gold>` is now a Minecraft color. The prefix is `[name] ` unless you pass one.

`destination()` and `broadcast()` send to every server of the router and to nowhere else: nothing appears in your
terminal or log file.

## Step 4: all at once

```python
router.registerLevel(
    'alert', '<red>[ALERT] ',
    file_method='error',
    routes=['origin', 'filelog', 'destination', 'broadcast'],
)
router.alert('<red>Disk is {{percent}}% full<reset>', percent=95)
```

## Complete program

```python
import time

from calagoapi import Panel
from calagoapi.extensions import enable
from hungerbridge import HungerBridgeError
from mapres import maps

from hungercore import MessageRouter

enable('minecraft', config={'bridge_token_id': 'calagoapi', 'bridge_token_secret': '9f2c...'})

with Panel(url='https://panel.example.com', api_key='c7sp_...') as panel:
    server = panel.minecraft.getServer('abc123', bridge_url='http://10.0.0.5:1913')

    router = MessageRouter(
        name='Bot',
        Servers=[server],
        log_path='logs',
        destination_maps=[maps.strip_colors],
    )
    router.registerLevel(
        'alert', '<red>[ALERT] ',
        file_method='error',
        routes=['origin', 'filelog', 'destination', 'broadcast'],
    )

    while True:
        server.refresh()
        used, limit = server.getDisk(), server.getDiskLimit()
        if limit and used / limit > 0.9:
            try:
                router.alert('<red>Disk is {{percent}}% full<reset>', percent=round(used / limit * 100))
            except HungerBridgeError as error:
                router.warn('Alert did not reach the server: {{error}}<reset>', error=error)
        time.sleep(600)
```

## How it works

```
router.alert(text, values)
  ├──► origin        terminal colors    ──► your terminal
  ├──► filelog       no colors          ──► logs/Bot_<date>.log
  ├──► destination   destination_maps   ──► server.bridge.log(message, level='ALERT')
  └──► broadcast     § colors           ──► server.bridge.broadcast(message, '[Bot] ')
```

- HungerCore calls only those two methods of a server. Any object with a `bridge` that has them works, which is how the
  example runs offline.
- A server that is offline raises its bridge's error out of `router.alert()`. Put `origin` and `filelog` first in
  `routes`: they are done by then, so the message is not lost.
- The servers are asked one after the other, and the ones after a failing server are skipped. When that matters, use one
  router per server, each with its own `name`.

## Next

Track 2: [05 · First webhook](../webhooks/05-first-webhook.md).
