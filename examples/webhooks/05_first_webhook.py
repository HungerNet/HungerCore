'''
Example 5: one program tells another that something happened.

    python examples/webhooks/05_first_webhook.py

Both sides run in this script. In real use the server runs in one program (your bot)
and the client in another (a backup script). PORT changes the port, 8080 by default.

What you will see:
    - a WebhookServer receiving an event from a WebhookClient
    - a request with the wrong token being refused
'''
import asyncio
import os

import requests

from hungercore.webhook import AsyncWebhookClient, WebhookServer

PORT = int(os.environ.get('PORT', 8080))
TOKEN = 'change-me'
URL = f'http://127.0.0.1:{PORT}/backups'

received = []


def onWebhook(event, data):
    print(f'received {event!r}: {data}')
    received.append(event)


async def sendWhenReady(client, event, **values):
    '''Sends an event, waiting for a server that is still starting.'''
    for _ in range(50):
        try:
            return await client.send(event, **values)
        except requests.ConnectionError:
            await asyncio.sleep(0.1)
    raise SystemExit('the server did not start')


async def main():
    server = WebhookServer(port=PORT, token=TOKEN, host='127.0.0.1', logLevel='warning')
    server.addEndpoint('/backups', onWebhook)
    running = asyncio.create_task(server.start())

    client = AsyncWebhookClient(URL, TOKEN)
    answer = await sendWhenReady(client, 'finished', world='survival', size_mb=812)
    print(f'the server answered {answer}')

    try:
        await AsyncWebhookClient(URL, 'wrong token').send('finished')
    except requests.HTTPError as error:
        print(f'refused with status {error.response.status_code}')

    await server.stop()
    await running


asyncio.run(main())
assert received == ['finished']
