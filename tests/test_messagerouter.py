from datetime import datetime
from pathlib import Path

import pytest
from mapres import datamap, maps

from hungercore import messagerouter
from hungercore.messagerouter import MessageRouter
from hungercore.utils.exceptions import InvalidLevelError


def test_file_prefix_uses_server_context(tmp_path):
    router = MessageRouter(
        name='Oxide_test',
        Servers=[],
        log_path=str(tmp_path),
        common_maps=[
            {'display_name': 'SMP', 'oxide_id': 'smp'},
            maps.time('America/Chicago'),
        ],
        prefix_maps=[maps.ascii_colors],
        file_prefix='[{{display_name}}/{{oxide_id}}] ',
        origin_output=False,
    )

    router.info('Oxide started.')

    log_file = next(Path(tmp_path).glob('Oxide_test_*.log'))
    contents = log_file.read_text(encoding='utf-8')
    assert '[SMP/smp] Oxide started.' in contents


@pytest.fixture
def router(tmp_path, request):
    router = MessageRouter(name=f'test_{request.node.name}', Servers=[], log_path=str(tmp_path / 'logs'))
    yield router
    for handler in list(router.logger.handlers):
        router.logger.removeHandler(handler)
        handler.close()


def readLog(router):
    return ''.join(path.read_text(encoding='utf-8') for path in sorted(router.log_path.glob('*.log')))


@pytest.mark.parametrize('text', [
    'restart at 12:30:45',
    '<Steve> hello',
    'cpu 50%idle%',
    "{'a': {'b': 1}} {{x}} ${HOME} $(id)",
    '{{upper(}} {{math.round(nope)}}',
])
def test_messages_that_look_like_templates_are_logged_unchanged(router, capsys, text):
    router.common_maps = [maps.math, maps.strings]
    router.info(text)

    assert text in capsys.readouterr().out
    assert text in readLog(router)


def test_known_tokens_still_resolve_next_to_unknown_ones(router):
    assert router.filelog('<red>{{name}} <unknown>', name='Steve') == 'Steve <unknown>'


def test_tokens_inside_context_values_are_not_resolved(router):
    router.common_maps = [{'secret': 'hunter2'}]

    assert router.filelog('{{chat}}', chat='{{secret}}') == '{{secret}}'


def test_missing_key_mode_of_a_map_is_respected(router):
    @datamap.braces(missing_key='placeholder')
    class Strict:
        known: str = 'yes'

    assert router.filelog('{{known}} {{nope}}', override_maps=[Strict()]) == 'yes <missing:nope>'


def test_messages_cannot_forge_log_entries(router):
    router.info('chat\n[00:00:00] [ERROR] forged\r[00:00:00] [ERROR] forged')

    lines = readLog(router).splitlines()
    assert len(lines) == 3
    assert not any(line.startswith('[00:00:00]') for line in lines)


def test_log_moves_to_a_new_file_each_day(router, monkeypatch):
    class Clock:
        day = 1

        @classmethod
        def now(cls):
            return datetime(2025, 1, cls.day)

    monkeypatch.setattr(messagerouter, 'datetime', Clock)
    router.info('monday')
    Clock.day = 2
    router.info('tuesday')

    first, second = [
        (router.log_path / f'{router.name}_2025-01-0{day}.log').read_text(encoding='utf-8') for day in (1, 2)
    ]
    assert 'monday' in first and 'tuesday' not in first
    assert 'tuesday' in second


def test_log_file_is_created_for_each_path_without_duplicates(router, tmp_path):
    MessageRouter(name=router.name, Servers=[], log_path=str(router.log_path))
    other = MessageRouter(name=router.name, Servers=[], log_path=str(tmp_path / 'other'))
    other.info('hello')

    assert readLog(router).count('hello') == 1
    assert readLog(other).count('hello') == 1


def test_empty_override_maps_disable_route_maps(router):
    assert router.filelog('<red>raw', override_maps=[]) == '<red>raw'


def test_custom_levels_accept_maps(router, capsys):
    router.registerLevel('notice', '[NOTICE] ', file_method='warn')
    router.notice('{{x}}', extra_maps=[{'x': 'resolved'}])

    assert '[NOTICE] resolved' in capsys.readouterr().out
    assert '[WARNING] resolved' in readLog(router)


def test_overriding_a_builtin_level_uses_its_prefix_and_still_logs(router, capsys):
    router.registerLevel('info', '[CUSTOM] ')
    router.info('text')

    assert '[CUSTOM] text' in capsys.readouterr().out
    assert '[INFO] text' in readLog(router)


@pytest.mark.parametrize('name', ['origin', 'logger', '_route'])
def test_levels_cannot_replace_router_attributes(router, name):
    with pytest.raises(InvalidLevelError):
        router.registerLevel(name, 'x')


@pytest.mark.parametrize('level', [None, 'unknown', 'custom'])
def test_filelog_accepts_any_level_origin_does(router, level):
    router.origin('text', level=level)
    router.filelog('text', level=level)

    assert '[INFO] text' in readLog(router)


def test_custom_levels_reach_the_log_file_by_default(router):
    router.registerLevel('success', '[OK] ')
    router.registerLevel('debug', '[DEBUG] ')
    router.registerLevel('console', '[CONSOLE] ', routes=['origin'])
    router.success('saved')
    router.debug('details')
    router.console('screen only')

    log = readLog(router)
    assert '[INFO] saved' in log
    assert '[DEBUG] details' in log
    assert 'screen only' not in log


def test_router_buffer_is_limited(tmp_path):
    router = MessageRouter(name='buffered', Servers=[], log_path=str(tmp_path), buffer_enabled=True, buffer_limit=2)
    for message in 'abc':
        router.origin(message, level=None)

    assert router.buffer.captured == ['b', 'c']


def test_control_characters_in_values_are_shown_not_sent(router, capsys):
    router.info('<red>{{player}}<reset>: {{message}} {{info.name}} {{error}}', player='\x1b[2JSteve', message='a\tb\x07\x9b1m',
                info={'name': '\x1b]0;title'}, error=ValueError('\x1b[0m'))
    shown = capsys.readouterr().out

    assert '\\x1b[2JSteve' in shown and 'a\tb\\x07\\x9b1m \\x1b]0;title \\x1b[0m' in shown
    assert '\x1b[2J' not in shown and '\x1b]' not in shown and '\x07' not in shown
    assert '\x1b[91m' in shown, 'the message itself still has colors'
    assert '\x1b' not in readLog(router)
