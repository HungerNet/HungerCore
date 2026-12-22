import pytest

from hungercore.utils import Buffer, Snapshot, methods
from hungercore.utils.exceptions import RemovedMethodError, RenamedMethodError


class Server:
    name = 'smp'

    def __init__(self, cpu=(1,)):
        self.cpu = list(cpu)

    def getRAM(self, rounding, gb):
        return 1

    getNetworkIn = getNetworkOut = getRAM

    def getCPU(self):
        return self.cpu.pop(0) if len(self.cpu) > 1 else self.cpu[0]

    def getUptime(self, formatted=False):
        return '1m' if formatted else 60


@pytest.mark.parametrize('duration', [0, 0.02])
def test_snapshot_without_players_or_tps(duration):
    snapshot = Snapshot(Server(), duration=duration, interval=0.01)

    assert snapshot.players is None
    assert snapshot.tps is None
    assert 'Online players' not in str(snapshot)


def test_snapshot_skips_samples_from_an_offline_server():
    assert Snapshot(Server(cpu=[None, 4]), duration=0.05, interval=0.01).cpu == 4
    assert Snapshot(Server(cpu=[None]), duration=0.02, interval=0.01).cpu is None


def test_snapshot_keeps_samples_when_there_are_too_few_to_drop():
    assert Snapshot(Server(), duration=0.02, interval=0.01, drop_outliers=50).cpu == 1


def test_snapshot_rounds_averages():
    cpu = Snapshot(Server(cpu=[1, 1, 2]), duration=0.2, interval=0.01).cpu

    assert cpu == round(cpu, 2)


class Example:
    def original(self):
        return 'called'


def test_removing_an_alias_keeps_the_original():
    obj = Example()
    methods.alias(obj.original, 'first')
    methods.alias(obj.first, 'second')
    methods.remove(obj.second)

    assert obj.original() == obj.first() == 'called'
    with pytest.raises(RemovedMethodError):
        obj.second()


def test_renaming_twice_retires_both_old_names():
    obj = Example()
    methods.rename(obj.original, 'first')
    methods.rename(obj.first, 'second')

    assert obj.second() == 'called'
    for name in ('original', 'first'):
        with pytest.raises(RenamedMethodError):
            getattr(obj, name)()


def test_buffer_keeps_the_newest_messages():
    buffer = Buffer(limit=2)
    for message in 'abc':
        buffer.append(message)

    assert buffer.captured == ['b', 'c']


def test_buffer_limit_can_be_disabled():
    buffer = Buffer(limit=None)
    for number in range(2000):
        buffer.append(number)

    assert len(buffer.captured) == 2000
    with pytest.raises(ValueError):
        Buffer(limit=0)
