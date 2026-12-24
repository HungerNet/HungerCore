'''
Example 4: send messages to Minecraft servers, as log lines and as chat.

    python examples/logging/04_logging_to_servers.py

No server is needed: DemoServer prints what a real one would receive. With
calagoapi-minecraft, pass the servers from panel.minecraft.getServer() instead.

What you will see:
    - destination(): a line in the log of every server
    - broadcast(): a chat message for every player, with Minecraft colors
    - an "alert" level that goes everywhere at once
    - a server that cannot be reached, without losing the message
'''
import tempfile

from mapres import maps

from hungercore import MessageRouter


class DemoBridge:
    '''The two methods MessageRouter needs; hungerbridge.BridgeClient has both.'''

    def __init__(self, name):
        self.name = name
        self.online = True

    def _receive(self, text):
        if not self.online:
            raise ConnectionError(f'{self.name} is offline')
        print(f'    {self.name} <- {text}')

    def log(self, message, level='INFO'):
        self._receive(f'log   [{level}] {message}')

    def broadcast(self, message, prefix=None):
        self._receive(f'chat  {prefix or ""}{message}')


class DemoServer:
    def __init__(self, name):
        self.name = name
        self.bridge = DemoBridge(name)


servers = [DemoServer('Survival'), DemoServer('Lobby')]
router = MessageRouter(
    name='Bot',
    Servers=servers,
    log_path=tempfile.mkdtemp(),
    destination_maps=[maps.strip_colors],      # no terminal colors in the server logs
)

print('destination:')
router.destination('Backup of <green>{{count}}<reset> worlds finished', count=3)

print('broadcast:')
router.broadcast('<gold>Restart in {{minutes}} minutes', minutes=5)
router.broadcast('<gold>Vote for us!', prefix='')

print('alert:')
router.registerLevel(
    'alert', '<red>[ALERT] ',
    file_method='error',
    routes=['origin', 'filelog', 'destination', 'broadcast'],
)
router.alert('<red>Disk is {{percent}}% full<reset>', percent=95)

# The bridge's errors reach you. origin and filelog come first in the list of
# routes, so the message is on screen and in the log before this one fails.
print('alert, with a server offline:')
servers[0].bridge.online = False
try:
    router.alert('<red>Disk is {{percent}}% full<reset>', percent=97)
except ConnectionError as error:
    router.warn('Alert did not reach every server: {{error}}<reset>', error=error)
