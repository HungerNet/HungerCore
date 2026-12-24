'''
Example 6: a handler per event, async and normal handlers, and slow work.

    python examples/webhooks/06_events_and_handlers.py

PORT changes the port, 8080 by default.

What you will see:
    - addHandler(): one function per event, next to the endpoint's own handler
    - an async handler using an asyncio.Queue, a normal one running in a thread
    - slow work moved to a task, so the sender does not wait for it
'''
import asyncio
import os
import threading
import time

import requests

from hungercore.webhook import AsyncWebhookClient, WebhookServer

PORT = int(os.environ.get('PORT', 8080))
TOKEN = 'change-me'

calls = []


async def main():
    queue = asyncio.Queue()
    tasks = set()

    def onAny(event, data):
        '''The endpoint's handler: runs first, for every event.'''
        calls.append(event)
        print(f'-> {event}')

    async def onJoin(data):
        '''async: runs on the event loop, so it can use the queue.'''
        await queue.put(data['player'])

    def onReport(data):
        '''Normal function: runs in a thread, so blocking is fine.'''
        time.sleep(0.2)
        print(f'   report written in the main thread: {threading.current_thread() is threading.main_thread()}')

    async def backup(world):
        await asyncio.sleep(0.5)
        print(f'   backup of {world} finished')

    async def onBackup(data):
        '''Starts slow work and returns, so the sender gets its answer now.'''
        task = asyncio.create_task(backup(data['world']))
        tasks.add(task)                       # asyncio keeps only a weak reference
        task.add_done_callback(tasks.discard)

    server = WebhookServer(port=PORT, token=TOKEN, host='127.0.0.1', logLevel='warning')
    server.addEndpoint('/events', onAny)
    server.addHandler('join', onJoin)
    server.addHandler('report', onReport)
    server.addHandler('backup', onBackup)
    running = asyncio.create_task(server.start())

    client = AsyncWebhookClient(f'http://127.0.0.1:{PORT}/events', TOKEN)
    for _ in range(50):
        try:
            await client.send('Join', player='Alex')      # event names ignore case
            break
        except requests.ConnectionError:
            await asyncio.sleep(0.1)
    print(f'   from the queue: {await queue.get()}')

    await client.send('report')

    started = time.monotonic()
    await client.send('backup', world='nether')
    print(f'   answered before the backup finished: {time.monotonic() - started < 0.5}')
    await asyncio.gather(*tasks)

    await client.send('unknown')              # no handler: only the endpoint's runs

    await server.stop()
    await running


asyncio.run(main())
assert calls == ['join', 'report', 'backup', 'unknown']
