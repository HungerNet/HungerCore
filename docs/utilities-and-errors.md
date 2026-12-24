# Utilities and errors

```python
from hungercore.utils import Buffer, Snapshot, clear, convert, methods, snapDateTime, snapSchedule
```

## Snapshot

Reads the resources of a server once, or averages them over a while:

```python
snapshot = Snapshot(server)                                              # now
snapshot = Snapshot(server, duration=10, interval=0.5, drop_outliers=2)  # average of 10 seconds

print(snapshot.cpu, snapshot.ram, snapshot.tps)
print(snapshot)
```

```text
Server: Survival
Uptime: 3h 12m
RAM: 3120.5
CPU: 87.5
Network (in): 120.5
Network (out): 480.25
TPS: 19.8
Online players: 14
```

| Argument | Default | Description |
| --- | --- | --- |
| `Server` | required | The server to read. |
| `rounding` | `2` | Decimals. |
| `duration` | `0.0` | Seconds to sample. `0` reads once. Blocks for this long. |
| `interval` | `0.5` | Seconds between samples. |
| `drop_outliers` | `0` | Highest and lowest samples to ignore, for each value. Skipped if there are too few samples. |
| `gb` | `False` | Passed on to the server's getters. |

Attributes: `ram`, `cpu`, `network_in`, `network_out`, `tps`, `players` (a count), `uptime` and
`uptime_formatted`. Units are the server's. What the server cannot tell is `None`, so check before you
compare. `players` and `uptime` are read once, not averaged.

The server needs `name`, `getRAM(rounding, gb)`, `getCPU()`, `getNetworkIn(rounding, gb)`,
`getNetworkOut(rounding, gb)` and `getUptime(formatted=False)`. `getTPS()` and `getPlayers('count')` are
optional.

### With CalagoAPI

A CalagoAPI server has the required methods, but keeps its resources in a cache until you call
`refresh()`, so every sample would be the same. A `MinecraftServer` also has TPS and players on
`server.bridge` instead of the server. This wrapper takes care of both:

```python
class SnapshotServer:
    '''A calagoapi-minecraft server, the way Snapshot reads it.'''

    def __init__(self, server):
        self.server = server

    def __getattr__(self, name):
        return getattr(self.server, name)

    def getRAM(self, rounding=2, gb=False):
        self.server.refresh()                    # Snapshot reads RAM first in every sample
        return self.server.getRAM(rounding, gb)

    def getTPS(self):
        tps = self.server.bridge.getTPS('1m')
        return tps if tps >= 0 else None         # -1: not known yet

    def getPlayers(self, mode='list'):
        bridge = self.server.bridge
        return bridge.getPlayerCount() if mode == 'count' else bridge.getPlayers()


print(Snapshot(SnapshotServer(server), duration=10))
```

For a server without HungerBridge, leave out `getTPS()` and `getPlayers()`.

## Schedules

`snapSchedule()` finds a round time for something that should happen soon, but not too soon:

```python
schedule = snapSchedule(minimumMinutes=30, snapMinutes=(0, 30))
# at 14:10 → in at least 30 minutes, at :00 or :30 → 15:00

schedule['scheduled']      # datetime of the result
schedule['formatted']      # '03:00 PM'
schedule['now'], schedule['minimum']
```

`snapDateTime(minimum, snap_minutes)` does the rounding for a `datetime` of your own and keeps its time
zone:

```python
from datetime import datetime

snapDateTime(datetime(2025, 1, 1, 14, 21), [0, 20, 40])      # 2025-01-01 14:40
```

Marks are whole minutes from 0 to 59. Anything else, or none, raises `ValueError`. Both only calculate:
waiting is up to you.

## Unit conversion

```python
convert.time(90, 's', 'min')               # 1.5
convert.byte(2048, 'mib', 'gib')           # 2.0
convert.byte(1, 'gb', 'mib', 2)            # 953.67, rounded to 2 decimals
```

| Function | Units |
| --- | --- |
| `convert.time(value, src, dst, rounding=None)` | `ns`, `us`, `ms`, `s`, `min`, `h`, `day` |
| `convert.byte(value, src, dst, rounding=None)` | `b`, `kb`, `mb`, `gb`, `tb` (steps of 1000), `kib`, `mib`, `gib`, `tib` (steps of 1024) |

Units are lower case. An unknown one raises `AttributeError`.

## Buffer

Keeps the most recent messages, and drops the oldest past its limit. MessageRouter
[uses one](messagerouter.md#buffer), and it works on its own:

```python
buffer = Buffer(limit=100)      # None: no limit
buffer.append('line')
buffer.captured                 # ['line']
buffer.flush()                  # print everything, then clear
```

| Method | Description |
| --- | --- |
| `append(message)` | add a message |
| `printCaptured()`, `clear()`, `flush()` | print, empty, or both |
| `enable()`, `disable()`, `toggle()` | change `enabled`. MessageRouter checks it, `append()` does not. |

## Method helpers

`methods` changes the methods of **one object**, not of its class. It helps a library keep old names alive,
or tell its users what happened to them:

```python
methods.alias(server.getStatus, 'status')         # both names work
methods.rename(server.getStatus, 'getState')      # getStatus() now raises RenamedMethodError
methods.remove(server.kill)                       # kill() now raises RemovedMethodError
methods.bind(server, greet)                       # greet(self) becomes server.greet()
methods.bind(server, greet, 'hello')              # ... under another name
```

| Function | Description |
| --- | --- |
| `alias(method, new_name)` | add a second name |
| `rename(method, new_name, stub=None)` | move to a new name. The old one raises `RenamedMethodError`, or calls `stub`. |
| `remove(method)` | make the method raise `RemovedMethodError` |
| `bind(obj, func, name=None)` | add a function as a method |
| `proxy(method)` | set the method on its object under its original name |

## Terminal

`clear()` clears the terminal.

## Errors

Import these from `hungercore.utils.exceptions`:

| Exception | Based on | When |
| --- | --- | --- |
| `InvalidLevelError` | `HungerCoreError` | `registerLevel()` with a name MessageRouter uses itself |
| `RenamedMethodError` | `InvalidMethodError` | calling a method renamed with `methods.rename()` |
| `RemovedMethodError` | `InvalidMethodError` | calling a method removed with `methods.remove()` |

Everything else raises the usual Python errors (`ValueError` for an argument that makes no sense), or
those of the library underneath: [`requests`](webhooks.md#clients) for webhook clients and
[`cloudflare`](email.md#sending) for email.
