# 08 · Monitoring

This builds on [04](../logging/04-logging-to-servers.md): you have a router and a server from `calagoapi-minecraft`.

## What you will build

A health check that averages a server's numbers for a few seconds, so one short spike does not wake anybody, and warns
about what is wrong.
Code: [examples/operations/08_monitoring.py](../../../examples/operations/08_monitoring.py).

```text
[14:03:21] [WARN]: Survival: TPS is 17.2
[14:03:21] [WARN]: Survival: RAM is 90% full
```

## Step 1: make the server readable

`Snapshot` calls getters such as `getRAM()` and `getTPS()` on the server. A CalagoAPI server keeps its resources until
`refresh()`, and has TPS and players on its bridge, so it needs a small wrapper:

```python
class SnapshotServer:
    '''A calagoapi-minecraft server, the way Snapshot reads it.'''

    def __init__(self, server):
        self.server = server

    def __getattr__(self, name):
        return getattr(self.server, name)        # everything else comes from the server

    def getRAM(self, rounding=2, gb=False):
        self.server.refresh()                    # Snapshot reads RAM first in every sample
        return self.server.getRAM(rounding, gb)

    def getTPS(self):
        tps = self.server.bridge.getTPS('1m')
        return tps if tps >= 0 else None         # -1: not known yet

    def getPlayers(self, mode='list'):
        bridge = self.server.bridge
        return bridge.getPlayerCount() if mode == 'count' else bridge.getPlayers()
```

## Step 2: take a snapshot

```python
from hungercore.utils import Snapshot

snapshot = Snapshot(SnapshotServer(server))
print(snapshot)                                  # a readable summary
print(snapshot.tps, snapshot.players)            # or single values
```

## Step 3: average it

```python
snapshot = Snapshot(SnapshotServer(server), duration=10, interval=0.5, drop_outliers=2)
```

This reads the server for 10 seconds, ignores the 2 highest and 2 lowest values of each kind, and averages the rest. It
blocks for as long.

## Complete program

With `SnapshotServer` from step 1 above it:

```python
import time

from calagoapi import Panel
from calagoapi.extensions import enable

from hungercore import MessageRouter
from hungercore.utils import Snapshot

enable('minecraft', config={'bridge_token_id': 'calagoapi', 'bridge_token_secret': '9f2c...'})
router = MessageRouter(name='Monitor', Servers=[], log_path='logs')


def check(server):
    snapshot = Snapshot(server, duration=10, drop_outliers=2)
    limit = server.getRAMLimit()
    warnings = []
    if snapshot.tps is not None and snapshot.tps < 18:
        warnings.append(f'TPS is {snapshot.tps}')
    if snapshot.ram is not None and limit and snapshot.ram > limit * 0.85:
        warnings.append(f'RAM is {snapshot.ram / limit:.0%} full')
    for warning in warnings:
        router.warn('{{server}}: {{warning}}<reset>', server=server.name, warning=warning)
    return warnings


with Panel(url='https://panel.example.com', api_key='c7sp_...') as panel:
    server = SnapshotServer(panel.minecraft.getServer('abc123', bridge_url='http://10.0.0.5:1913'))
    while True:
        try:
            check(server)
        except Exception as error:               # the server restarts, the panel is down, ...
            router.error('Check failed: {{error}}<reset>', error=error)
        time.sleep(60)
```

## How it works

- What the server cannot tell is `None`: TPS without a bridge, or everything while it is offline. Compare only after checking
  for `None`, because `None < 18` raises an error.
- Offline samples are left out of the average, instead of counting as 0.
- `players` and `uptime` are read once at the end.
- Units are the server's: CalagoAPI gives MiB, or GiB with `gb=True`. For others there is `convert`:

  ```python
  from hungercore.utils import convert

  convert.byte(8, 'gib', 'mib')                  # 8192.0
  convert.time(snapshot.uptime, 'ms', 'h', 1)    # uptime in hours, 1 decimal
  ```

## Next

[09 · Email alerts](09-email-alerts.md): tell somebody who is not looking at the terminal.
