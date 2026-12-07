from pathlib import Path

from mapres import maps

from hungercore.messagerouter import MessageRouter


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
