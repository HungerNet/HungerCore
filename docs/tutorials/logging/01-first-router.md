# 01 · First router

This is the starting point: you need Python 3.9+ and nothing else.

## What you will build

A script that reports what it does, in color on the terminal and as plain text in a log file.
Code: [examples/logging/01_first_router.py](../../../examples/logging/01_first_router.py).

```text
[14:03:21] [INFO]: Backup started
[14:03:21] [INFO]: Saved 3 worlds to /backups
[14:03:21] [WARN]: Only 12 GB left on the backup disk
[14:03:21] [ERROR]: Could not copy nether: disk full
```

## Step 1: create a router

```bash
pip install hungercore
```

```python
from hungercore import MessageRouter

router = MessageRouter(name='Backup', Servers=[], log_path='logs')
router.info('Backup started<reset>')
```

`name` names the log file, `log_path` is its folder, and `Servers` stays empty until
[04](04-logging-to-servers.md).

The default prefix colors the line, and a terminal keeps a color until it gets another one. `<reset>` at the
end switches it off again.

## Step 2: pass values

```python
router.info('Saved {{count}} worlds to {{target}}<reset>', count=3, target='/backups')
```

The message is a **template**: `{{count}}` is replaced with the value of `count`. An f-string would look the
same here, but it is not safe for text that other people write. [03](03-templates-and-player-text.md) shows why,
so get used to values now.

## Step 3: warnings, errors and colors

```python
router.info('Saved <green>{{count}}<white> worlds<reset>', count=3)
router.warn('Only {{free}} GB left on the backup disk<reset>', free=12)
router.error('Could not copy {{world}}: {{error}}<reset>', world='nether', error=error)
```

## Complete program

```python
import shutil
from pathlib import Path

from hungercore import MessageRouter

SOURCE = Path('worlds')
TARGET = Path('backups')

router = MessageRouter(name='Backup', Servers=[], log_path='logs')

router.info('Backup started<reset>')
TARGET.mkdir(exist_ok=True)

count = 0
for world in sorted(SOURCE.glob('*/')):
    try:
        shutil.make_archive(str(TARGET / world.name), 'zip', world)
        count += 1
    except OSError as error:
        router.error('Could not copy {{world}}: {{error}}<reset>', world=world.name, error=error)
router.info('Saved <green>{{count}}<white> worlds to {{target}}<reset>', count=count, target=TARGET)

free = shutil.disk_usage(TARGET).free // 1024**3
if free < 20:
    router.warn('Only {{free}} GB left on the backup disk<reset>', free=free)
```

## How it works

```
router.info(text, values)
  ├──► origin    <red> → terminal color    prefix + message    ──► your terminal
  └──► filelog   <red> → nothing           time, level         ──► logs/Backup_<date>.log
```

- Each **route** formats the message for its own target. That is why the terminal has colors and the file
  does not, from the same text.
- A new log file starts every day, also while the program keeps running.
- Unknown tokens are left alone. `12:30:45` or `<Alex>` in a message is printed as it is, and logging never raises
  an error because of a message.

## Next

[02 · Levels and routes](02-levels-and-routes.md): your own levels, and where they go.
