'''
Example 2: your own levels, and choosing where each one goes.

    python examples/logging/02_levels_and_routes.py

What you will see:
    - a "success" level in the terminal and the log file
    - a "progress" level that only the terminal gets
    - an "audit" level that only the log file gets
    - the buffer, which keeps terminal lines while the terminal is switched off
'''
import tempfile
from pathlib import Path

from hungercore import MessageRouter

LOGS = Path(tempfile.mkdtemp()) / 'logs'

router = MessageRouter(
    name='Deploy',
    Servers=[],
    log_path=str(LOGS),
    info_prefix='<gray>[%hh%:%mm%] <white>',
    buffer_enabled=True,
)

router.registerLevel('success', '<green>[%hh%:%mm%] DONE ')
router.registerLevel('progress', '<dark_gray>  ... ', routes=['origin'])
router.registerLevel('audit', '', file_method='warning', routes=['filelog'])

router.info('Deploying {{version}}<reset>', version='1.4.0')
router.progress('copying files<reset>')
router.audit('{{user}} deployed {{version}}', user='alex', version='1.4.0')
router.success('{{version}} is live<reset>', version='1.4.0')

# switch the terminal off, but keep collecting its lines
router.buffer.clear()
router.disableOriginOutput()
router.info('written while the terminal was off<reset>')
router.enableOriginOutput()

print(f'\n{len(router.buffer.captured)} line was held back:')
router.buffer.flush()

for path in LOGS.iterdir():
    print(f'\n{path.name}')
    print(path.read_text(encoding='utf-8'))
