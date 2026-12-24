# 02 · Levels and routes

This builds on [01](01-first-router.md): you have a router and pass values to it.

## What you will build

A deploy log with three levels of its own: `success` for everyone, `progress` that only the terminal shows, and
`audit` that only the log file gets.
Code: [examples/logging/02_levels_and_routes.py](../../../examples/logging/02_levels_and_routes.py).

```text
[14:03] Deploying 1.4.0
  ... copying files
[14:03] DONE 1.4.0 is live
```

## Step 1: change the prefixes

```python
router = MessageRouter(
    name='Deploy', Servers=[], log_path='logs',
    info_prefix='<gray>[%hh%:%mm%] <white>',
)
```

`%hh%` and `%mm%` are the current time. `warn_prefix` and `error_prefix` work the same way. Prefixes are for the
terminal: the log file always has its own time and level.

## Step 2: add levels

```python
router.registerLevel('success', '<green>[%hh%:%mm%] DONE ')
router.success('{{version}} is live<reset>', version='1.4.0')
```

`registerLevel()` adds a method with the level's name. Like `info()`, it writes to the terminal and the log file.

## Step 3: choose the routes

```python
router.registerLevel('progress', '<dark_gray>  ... ', routes=['origin'])
router.registerLevel('audit', '', file_method='warning', routes=['filelog'])
```

`origin` is the terminal, `filelog` the log file. `file_method` is the level shown in the file: `audit` lines
are marked `[WARNING]`, so they are easy to find.

## Step 4: hold back output

When something else needs the terminal, such as a menu, collect the lines and print them later:

```python
router = MessageRouter(..., buffer_enabled=True)

router.disableOriginOutput()
router.info('written while the terminal was off<reset>')
router.enableOriginOutput()
router.buffer.flush()
```

With `buffer_enabled=True`, the buffer keeps **every** terminal line, also those that were printed. Call
`router.buffer.clear()` before you switch the output off, so `flush()` prints only the new ones.

## Complete program

```python
import getpass

from hungercore import MessageRouter

VERSION = '1.4.0'

router = MessageRouter(
    name='Deploy',
    Servers=[],
    log_path='logs',
    info_prefix='<gray>[%hh%:%mm%] <white>',
    buffer_enabled=True,
)
router.registerLevel('success', '<green>[%hh%:%mm%] DONE ')
router.registerLevel('progress', '<dark_gray>  ... ', routes=['origin'])
router.registerLevel('audit', '', file_method='warning', routes=['filelog'])


def deploy(version):
    for step in ('copying files', 'updating the config', 'starting'):
        router.progress('{{step}}<reset>', step=step)


router.info('Deploying {{version}}<reset>', version=VERSION)
router.audit('{{user}} deployed {{version}}', user=getpass.getuser(), version=VERSION)

router.buffer.clear()
router.disableOriginOutput()        # quiet while it runs
deploy(VERSION)
router.enableOriginOutput()

if input('Show the steps? [y/N] ').lower() == 'y':
    router.buffer.flush()
router.success('{{version}} is live<reset>', version=VERSION)
```

## How it works

- A level is a prefix, a list of routes and a log file level. `info`, `warn` and `error` are levels too, and
  registering one of them again replaces it.
- Routes run in the order of the list. That matters once one of them can fail, as in
  [04](04-logging-to-servers.md).
- Names that MessageRouter uses itself, such as `origin`, raise `InvalidLevelError`.
- The buffer keeps the last 1000 lines (`buffer_limit`), so it cannot fill the memory of a program that runs for
  months.

## Next

[03 · Templates and player text](03-templates-and-player-text.md): what templates can do, and what players must not.
