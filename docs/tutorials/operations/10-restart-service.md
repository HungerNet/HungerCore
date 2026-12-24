# 10 · Capstone: restart service

This brings together every track: logging (01–04), webhooks (05–07), snapshots (08) and email (09).

## What you will build

A service that runs next to your server. When a webhook asks for a restart, it

- picks the next quarter of an hour that is at least 5 minutes away,
- warns the players in chat as the time comes closer,
- restarts the server and waits until it is back,
- logs all of it and emails a snapshot to the admins.

Code: [examples/operations/10_restart_service.py](../../../examples/operations/10_restart_service.py). It runs offline, with a
countdown of 3 seconds.

## Step 1: find the time

```python
from hungercore.utils import snapSchedule

schedule = snapSchedule(minimumMinutes=5, snapMinutes=(0, 15, 30, 45))
schedule['scheduled']       # at 14:03 → 14:15, at 14:11 → 14:30
schedule['formatted']       # '02:15 PM'
```

Players remember "a quarter past" better than 14:08.

## Step 2: answer the webhook first

The restart takes minutes, and the sender waits 5 seconds ([06](../webhooks/06-events-and-handlers.md)). Everything here
blocks (sleeping, the panel, email), so the handler starts a thread instead of an asyncio task:

```python
def onRestart(self, data):
    if not self._busy.acquire(blocking=False):
        self.router.warn('A restart is already planned, request ignored<reset>')
        return
    threading.Thread(target=self._run, args=(self.plan(), reason), daemon=True).start()
```

The lock makes sure that two requests do not restart the server twice. `_run()` releases it at the end, whatever happens.

## Step 3: count down

```python
for seconds in (600, 300, 60, 30, 10):
    wait = (target - datetime.now()).total_seconds() - seconds
    if wait < 0:
        continue                              # the restart is closer than this warning
    time.sleep(wait)
    self.router.broadcast('<gold>Restart in {{seconds}} seconds', seconds=seconds)
```

Each wait is calculated from the target time, so a slow broadcast does not move the restart.

## Step 4: expect the server to be down

A server that needs a restart may not answer. `broadcast()` and `destination()` raise an error then
([04](../logging/04-logging-to-servers.md)), which must not stop the restart. So `_tell()` logs such errors and carries on.

## Complete program

`SnapshotServer` is the wrapper from [08](08-monitoring.md#step-1-make-the-server-readable). Put it in a file
`snapshot_server.py`, or above this program.

```python
import asyncio
import os
import threading
import time
from datetime import datetime

from calagoapi import Panel
from calagoapi.extensions import enable
from mapres import maps

from hungercore import MessageRouter
from hungercore.email import EmailClient, EmailManager
from hungercore.utils import Snapshot, snapSchedule
from hungercore.webhook import WebhookServer

from snapshot_server import SnapshotServer


class RestartService:
    def __init__(self, server, router, mail, admins, plan=None, warnAt=(600, 300, 60, 30, 10)):
        self.server = server
        self.router = router
        self.mail = mail
        self.admins = admins
        self.plan = plan or (lambda: snapSchedule(5, (0, 15, 30, 45)))
        self.warnAt = sorted(warnAt, reverse=True)
        self._busy = threading.Lock()
        router.registerLevel('notice', '<aqua>[%hh%:%mm%:%ss%] ', routes=['origin', 'filelog', 'destination'])

    def onRestart(self, data):
        '''Webhook handler: plans the restart and returns, the rest runs in a thread.'''
        if not self._busy.acquire(blocking=False):
            self.router.warn('A restart is already planned, request ignored<reset>')
            return
        reason = str(data.get('reason') or 'maintenance')
        threading.Thread(target=self._run, args=(self.plan(), reason), daemon=True).start()

    def _run(self, schedule, reason):
        try:
            self._restart(schedule, reason)
        except Exception as error:            # nobody else would see it in this thread
            self.router.error('Restart failed: {{error}}<reset>', error=error)
        finally:
            self._busy.release()

    def _restart(self, schedule, reason):
        self._tell(self.router.notice, 'Restart at {{time}}: {{reason}}<reset>', time=schedule['formatted'], reason=reason)
        self._countdown(schedule['scheduled'])

        self.server.restart()
        if not self.server.waitForOnline(timeout=300):
            raise TimeoutError(f'{self.server.name} did not come back within 5 minutes')

        snapshot = Snapshot(self.server)
        self._tell(self.router.notice, '{{server}} is back, {{ram}} MiB used<reset>', server=self.server.name, ram=snapshot.ram)
        self.mail.send(f'{self.server.name} restarted', to=self.admins, text=f'Reason: {reason}\n\n{snapshot}')

    def _countdown(self, target):
        for seconds in self.warnAt:
            wait = (target - datetime.now()).total_seconds() - seconds
            if wait < 0:
                continue                      # planned closer than this warning
            time.sleep(wait)
            self._tell(self.router.broadcast, '<gold>Restart in {{seconds}} seconds', seconds=seconds)
        time.sleep(max(0, (target - datetime.now()).total_seconds()))

    def _tell(self, send, text, **values):
        '''Sends to the server, which may be the one that is down and needs the restart.'''
        try:
            send(text, **values)
        except Exception as error:
            self.router.warn('Could not reach the server: {{error}}<reset>', error=error)


class RestartServer(SnapshotServer):
    def waitForOnline(self, timeout=120):
        '''Also waits for HungerBridge, which starts later than the server.'''
        return self.server.waitForOnline(timeout=timeout) and self.server.waitForBridge(timeout=timeout)


enable('minecraft', config={
    'bridge_token_id': os.environ['HB_TOKEN_ID'],
    'bridge_token_secret': os.environ['HB_TOKEN_SECRET'],
})

with Panel(url=os.environ['CALAGOPUS_URL'], api_key=os.environ['CALAGOPUS_API_KEY']) as panel:
    server = RestartServer(panel.minecraft.getServer(os.environ['MC_SERVER'], bridge_url=os.environ['HB_URL']))
    router = MessageRouter(
        name='Restarts', Servers=[server], log_path='logs', destination_maps=[maps.strip_colors],
    )
    manager = EmailManager(os.environ['CLOUDFLARE_API_TOKEN'], os.environ['CLOUDFLARE_ACCOUNT_ID'])
    mail = EmailClient('HungerNet', 'noreply@example.com', manager)
    service = RestartService(server, router, mail, ['admin@example.com'])

    webhooks = WebhookServer(port=8080, token=os.environ['WEBHOOK_TOKEN'], host='127.0.0.1', logLevel='warning')
    webhooks.addEndpoint('/server', lambda event, data: router.info('Webhook: {{event}}<reset>', event=event))
    webhooks.addHandler('restart', service.onRestart)
    asyncio.run(webhooks.start())
```

Ask for a restart, from a cron job, a deploy script or a Discord command:

```python
import os

from hungercore.webhook import WebhookClient

WebhookClient('http://127.0.0.1:8080/server', os.environ['WEBHOOK_TOKEN']).send('restart', reason='update to 1.4.0')
```

## How it works

```
webhook "restart" ──► onRestart ──► {"status": "ok"}
                          │ thread
                          ▼
       snapSchedule ──► countdown ──► server.restart() ──► waitForOnline() ──► Snapshot
             │              │                                                      │
        router.notice   router.broadcast                              router.notice, mail.send
```

- `reason` comes from the webhook and only ever becomes a value or plain text, never part of a template
  ([03](../logging/03-templates-and-player-text.md)).
- `RestartService` knows nothing about CalagoAPI, Cloudflare or the time of day: it gets a server, a router, a mail client and
  a `plan`. That is why the example can run it with stand-ins, and why you can test yours the same way.
- The thread is a daemon: if you stop the service during the countdown, the restart does not happen.

## Where to go from here

- Accept requests from other machines with `HTTPSWebhookServer` ([07](../webhooks/07-going-https.md)).
- Restart on low TPS: call `service.onRestart({'reason': 'low TPS'})` from the check in [08](08-monitoring.md).
- Reference guides: [MessageRouter](../../messagerouter.md), [Webhooks](../../webhooks.md), [Email](../../email.md),
  [Utilities and errors](../../utilities-and-errors.md).
