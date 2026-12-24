'''
Example 1: a script that logs to the terminal and to a file.

    python examples/logging/01_first_router.py

What you will see:
    - colored lines with a time in the terminal
    - the same lines, without colors, in logs/Backup_<date>.log
'''
import tempfile
from pathlib import Path

from hungercore import MessageRouter

# a temporary folder keeps this example from leaving files behind; use e.g. 'logs'
LOGS = Path(tempfile.mkdtemp()) / 'logs'

router = MessageRouter(name='Backup', Servers=[], log_path=str(LOGS))

router.info('Backup started<reset>')
router.info('Saved <green>{{count}}<white> worlds to {{target}}<reset>', count=3, target='/backups')
router.warn('Only {{free}} GB left on the backup disk<reset>', free=12)
router.error('Could not copy {{world}}: {{error}}<reset>', world='nether', error=OSError('disk full'))

# what the log file contains
for path in LOGS.iterdir():
    print(f'\n{path.name}')
    print(path.read_text(encoding='utf-8'))
