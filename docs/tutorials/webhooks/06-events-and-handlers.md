# 06 · Events and handlers

This builds on [05](05-first-webhook.md): you can send an event and receive it.

## What you will build

A receiver with one function per event: one that hands work to asyncio, one that blocks, and one that starts something
slow without keeping the sender waiting.
Code: [examples/webhooks/06_events_and_handlers.py](../../../examples/webhooks/06_events_and_handlers.py).

## Step 1: a function per event

```python
server.addEndpoint('/events', onAny)         # onAny(event, data), for every event
server.addHandler('join', onJoin)            # onJoin(data), only for "join"
server.addHandler('report', onReport)
```

The endpoint is still needed: it is the address that accepts requests. Its handler runs first, then the one for the
event. Events without a handler are accepted, so `onAny` is a good place to log them.

## Step 2: async or not

```python
async def onJoin(data):
    await queue.put(data['player'])          # on the event loop: queues, tasks, discord.py

def onReport(data):
    path.write_text(render(data))            # in a thread: files, requests, databases
```

| Handler | May block | May use asyncio objects |
| --- | --- | --- |
| `async def` | no, it would stop everything else on the loop | yes |
| `def` | yes | no |

## Step 3: slow work

The sender gets its answer when your handlers are done, and gives up after 5 seconds by default. A backup takes longer, so
start it and return:

```python
tasks = set()

async def onBackup(data):
    task = asyncio.create_task(backup(data['world']))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
```

The set is needed because asyncio itself does not keep running tasks alive.

## Complete program

```python
import asyncio
import os

from hungercore import MessageRouter
from hungercore.webhook import WebhookServer

router = MessageRouter(name='Events', Servers=[], log_path='logs')
joins = asyncio.Queue()
tasks = set()


def onAny(event, data):
    router.info('Webhook: {{event}}<reset>', event=event)


async def onJoin(data):
    await joins.put(str(data.get('player')))


def onReport(data):
    with open('reports.txt', 'a', encoding='utf-8') as file:
        file.write(f'{data}\n')


async def backup(world):
    process = await asyncio.create_subprocess_exec('tar', '-czf', 'backup.tar.gz', '--', world)
    if await process.wait() == 0:
        router.info('Backup of {{world}} finished<reset>', world=world)
    else:
        router.error('Backup of {{world}} failed<reset>', world=world)


async def onBackup(data):
    world = data.get('world')
    if world not in ('survival', 'nether'):               # never pass on names unchecked
        router.warn('Unknown world: {{world}}<reset>', world=world)
        return
    task = asyncio.create_task(backup(world))
    tasks.add(task)
    task.add_done_callback(tasks.discard)


async def greet():
    while True:
        router.info('Welcome, {{player}}!<reset>', player=await joins.get())


async def main():
    server = WebhookServer(port=8080, token=os.environ['WEBHOOK_TOKEN'], host='127.0.0.1', logLevel='warning')
    server.addEndpoint('/events', onAny)
    server.addHandler('join', onJoin)
    server.addHandler('report', onReport)
    server.addHandler('backup', onBackup)

    greeter = asyncio.create_task(greet())                # keep a reference, like in onBackup
    await server.start()                                  # until Ctrl+C


asyncio.run(main())
```

Send it something:

```python
import os

from hungercore.webhook import WebhookClient

client = WebhookClient('http://127.0.0.1:8080/events', os.environ['WEBHOOK_TOKEN'])
client.send('join', player='Alex')
client.send('backup', world='survival')       # returns while the backup runs
```

## How it works

```
request ──► onAny (thread) ──► onJoin (event loop) ──► {"status": "ok"} ──► sender continues
                          └──► onBackup ── create_task ──► backup() keeps running
```

- An exception in a handler gives the sender status 500, and the server logs it. An exception in a task you started does
  not reach anybody, so handle errors inside the task.
- Two requests can run the same normal handler at the same time. Protect shared state with a `threading.Lock`, as
  [10](../operations/10-restart-service.md) does.
- In asyncio code, send with `AsyncWebhookClient` and `await client.send(...)`.

## Next

[07 · Going HTTPS](07-going-https.md): events from another machine.
