'''
Example 10: a service that restarts a server when a webhook asks for it.

    python examples/operations/10_restart_service.py

Runs offline: the server and the mail account are stand-ins, and the countdown takes
3 seconds instead of minutes. PORT changes the port, 8080 by default.

What you will see, all of HungerCore together:
    - a webhook that plans a restart at the next quarter of an hour
    - warnings in chat, a log on screen, on disk and in the server
    - a second request being ignored while a restart is planned
    - a snapshot and an email once the server is back
'''
import asyncio
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import requests
from mapres import maps

from hungercore import MessageRouter
from hungercore.email import EmailClient, EmailManager
from hungercore.utils import Snapshot, snapSchedule
from hungercore.webhook import AsyncWebhookClient, WebhookServer

PORT = int(os.environ.get('PORT', 8080))
TOKEN = 'change-me'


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


# --- stand-ins, so the example runs anywhere ---

class DemoServer:
    name = 'Survival'

    def __init__(self):
        self.restarts = 0
        self.bridge = SimpleNamespace(
            log=lambda message, level='INFO': print(f'    server log <- [{level}] {message}'),
            broadcast=lambda message, prefix=None: print(f'    chat       <- {prefix}{message}'),
        )

    def restart(self):
        self.restarts += 1

    def waitForOnline(self, timeout=120):
        return True

    def getRAM(self, rounding=2, gb=False):
        return 2048.0

    getNetworkIn = getNetworkOut = getRAM

    def getCPU(self):
        return 35.0

    def getUptime(self, formatted=False):
        return '4s' if formatted else 4000


def soon():
    '''Like snapSchedule(), but 3 seconds from now.'''
    scheduled = datetime.now() + timedelta(seconds=3)
    return {'scheduled': scheduled, 'formatted': scheduled.strftime('%I:%M:%S %p')}


async def main():
    server = DemoServer()
    router = MessageRouter(
        name='Restarts', Servers=[server], log_path=tempfile.mkdtemp(), destination_maps=[maps.strip_colors],
    )

    sent = asyncio.Event()
    loop = asyncio.get_running_loop()

    def send(**email):
        print(f'    email      <- {email["subject"]}\n{email["text"]}')
        loop.call_soon_threadsafe(sent.set)
        return SimpleNamespace(delivered=email['to'], queued=[])

    manager = EmailManager(api_token='not-a-real-token', account_id='not-a-real-account')
    manager.client = SimpleNamespace(email_sending=SimpleNamespace(send=send))
    mail = EmailClient('HungerNet', 'noreply@example.com', manager)

    service = RestartService(server, router, mail, 'admin@example.com', plan=soon, warnAt=(2, 1))

    webhooks = WebhookServer(port=PORT, token=TOKEN, host='127.0.0.1', logLevel='warning')
    webhooks.addEndpoint('/server', lambda event, data: router.info('Webhook: {{event}}<reset>', event=event))
    webhooks.addHandler('restart', service.onRestart)
    running = asyncio.create_task(webhooks.start())

    client = AsyncWebhookClient(f'http://127.0.0.1:{PORT}/server', TOKEN)
    for _ in range(50):
        try:
            await client.send('restart', reason='update to 1.4.0')
            break
        except requests.ConnectionError:
            await asyncio.sleep(0.1)
    await client.send('restart', reason='me too')         # ignored, one is planned

    await asyncio.wait_for(sent.wait(), 30)
    await webhooks.stop()
    await running
    assert server.restarts == 1


if __name__ == '__main__':
    asyncio.run(main())
