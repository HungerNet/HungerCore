'''
Example 8: a health report from server snapshots.

    python examples/operations/08_monitoring.py

No server is needed: DemoServer makes the numbers up. See the tutorial for the few
lines that connect a CalagoAPI server.

What you will see:
    - Snapshot, once and averaged over several samples
    - a server that cannot tell its TPS or players
    - convert for units, and warnings through a MessageRouter
'''
import tempfile

from hungercore import MessageRouter
from hungercore.utils import Snapshot, convert


class DemoServer:
    '''Everything Snapshot reads.'''
    name = 'Survival'

    def __init__(self):
        self.load = [35.0, 36.0, 34.0, 390.0, 35.0]       # one short spike

    def getRAM(self, rounding=2, gb=False):
        return round(convert.byte(7340, 'mib', 'gib'), rounding) if gb else 7340.0

    def getCPU(self):
        self.load.append(self.load.pop(0))
        return self.load[-1]

    def getNetworkIn(self, rounding=2, gb=False):
        return 120.5

    def getNetworkOut(self, rounding=2, gb=False):
        return 480.25

    def getUptime(self, formatted=False):
        return '3h 12m' if formatted else 11_520_000


class DemoMinecraftServer(DemoServer):
    '''Two optional methods add TPS and players.'''

    def getTPS(self):
        return 17.2

    def getPlayers(self, mode='list'):
        return 2 if mode == 'count' else ['Alex', 'Steve']


router = MessageRouter(name='Monitor', Servers=[], log_path=tempfile.mkdtemp())
RAM_LIMIT = convert.byte(8, 'gib', 'mib')


def check(server):
    '''Takes a smoothed snapshot, logs what is wrong and returns the warnings.'''
    snapshot = Snapshot(server, duration=0.5, interval=0.05, drop_outliers=2)
    warnings = []
    if snapshot.tps is not None and snapshot.tps < 18:
        warnings.append(f'TPS is {snapshot.tps}')
    if snapshot.ram is not None and snapshot.ram > RAM_LIMIT * 0.85:
        warnings.append(f'RAM is {snapshot.ram / RAM_LIMIT:.0%} full')
    if snapshot.cpu is not None and snapshot.cpu > 200:
        warnings.append(f'CPU is at {snapshot.cpu}%')
    for warning in warnings:
        router.warn('{{server}}: {{warning}}<reset>', server=server.name, warning=warning)
    return warnings


print(Snapshot(DemoServer()))                             # no TPS, no players
print()
print(Snapshot(DemoMinecraftServer()))
print()

warnings = check(DemoMinecraftServer())
assert warnings == ['TPS is 17.2', 'RAM is 90% full'], warnings      # the CPU spike was dropped
