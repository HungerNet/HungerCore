# MessageRouter

`MessageRouter` takes one message and sends it to the terminal, a log file, server logs
and in-game chat, formatted for each of them.

```python
from hungercore import MessageRouter

router = MessageRouter(name='Bot', Servers=[server], log_path='logs')

router.info('Backup of {{world}} finished<reset>', world='nether')
router.warn('Disk is almost full<reset>')
router.error('Backup failed: {{error}}<reset>', error=error)
```

## Routes

| Route | Goes to | Default maps | Format |
| --- | --- | --- | --- |
| `origin` | your terminal, and the [buffer](#buffer) | `maps.ascii_colors` | level prefix + message |
| `filelog` | `<log_path>/<name>_<date>.log` | `maps.strip_colors` | `[HH:MM:SS] [LEVEL] ` + `file_prefix` + message |
| `destination` | the log of every server: `server.bridge.log(message, level=...)` | `maps.ascii_colors` | message |
| `broadcast` | the chat of every server: `server.bridge.broadcast(message, prefix)` | `maps.mc_colors` | message, prefix passed separately |

`info()`, `warn()` and `error()` send to `origin` and `filelog`. Each route is also a
method, for sending to just that one. It returns the text it sent:

```python
router.destination('Backup finished', level='info')
router.broadcast('<gold>Restart in {{minutes}} minutes', minutes=5)       # prefix '[Bot] '
router.broadcast('<gold>Vote for us!', prefix='')                         # no prefix
```

`destination` keeps terminal colors by default. Pass
`destination_maps=[maps.strip_colors]` for plain server logs.

If a server cannot be reached, the error from its bridge is raised, and the servers after it
do not get the message.

## Options

| Argument | Default | Description |
| --- | --- | --- |
| `name` | required | Name of the log files, the Python logger and the chat prefix. Use a different one per router, see [Log files](#log-files). |
| `Servers` | required | Servers for `destination` and `broadcast`. `[]` for none. |
| `log_path` | required | Folder of the log files, created if missing. |
| `info_prefix`, `warn_prefix`, `error_prefix` | color, time and level | Terminal prefixes, e.g. `'<white>[%hh%:%mm%:%ss%] [INFO]: '`. |
| `file_prefix` | `None` | Text before every message in the log file. |
| `common_maps` | `[]` | Maps for every route and prefix. |
| `origin_maps`, `destination_maps`, `broadcast_maps`, `file_maps` | see [Routes](#routes) | Maps of one route. Replaces its default. |
| `prefix_maps` | `[maps.ascii_colors, maps.time]` | Maps of the level prefixes. |
| `origin_output` | `True` | Print to the terminal. Also `enableOriginOutput()` and `disableOriginOutput()`. |
| `buffer_enabled` | `False` | Keep terminal lines in `router.buffer`. |
| `buffer_limit` | `1000` | Lines the buffer keeps. `None` for no limit. |

## Messages are templates

Tokens in a message are filled in by [MapRes](https://github.com/HungerNet/MapRes), from the
values you pass and from the maps of the route.

```python
router.info('{{player.name}} has {{player.coins}} coins', player={'name': 'Alex', 'coins': 40})
```

- **Unknown tokens stay as they are.** `12:30:45`, `<Alex>` and `{{typo}}` are logged
  unchanged, and logging never fails because of what a message contains.
- `{{ name }}` with spaces is not a token.
- When a name exists in several places, the value you pass wins, then `common_maps`, then
  the maps of the route, then `extra_maps`.
- These names cannot be used for values, because the methods use them: `text`, `level`,
  `maps`, `extra_maps`, `override_maps` and `self`. `prefix` is an argument of
  `broadcast()`.

### Player text

Pass anything a player can control as a value, not as part of the message:

```python
router.info('{{player}}: {{message}}', player=name, message=text)  # safe
router.info(f'{name}: {text}')                                     # resolves tokens the player typed
```

Tokens inside a value are never resolved, and control characters in it, such as terminal
escape codes, are shown (`\x1b[2J`) instead of run. This also covers values inside dicts, lists
and tuples, and exceptions. The [tutorial](tutorials/logging/03-templates-and-player-text.md)
shows the difference.

### Colors

`<red>`, `<green>`, `<gold>`, `<aqua>`, `<bold>`, `<reset>` and the other color names of
MapRes work on every route: as terminal colors, as `§` codes in chat, and removed in log files.

A terminal color stays on until the next one, also after the line ends. End colored
messages, and messages with one of the default prefixes, with `<reset>`.

### Time

The prefixes can use `%hh%`, `%mm%`, `%ss%`, `%DD%`, `%MM%`, `%YYYY%`, `%weekday%` and the
other names of `maps.time`. For another time zone, or to use them in messages too:

```python
from mapres import maps

MessageRouter(..., prefix_maps=[maps.ascii_colors, maps.time('Europe/Berlin')])   # prefixes
MessageRouter(..., common_maps=[maps.time('Europe/Berlin')])                      # prefixes and messages
```

The time in log files is always the system's.

### Maps

A map is a dict, or one of MapRes' own maps and classes:

```python
router = MessageRouter(
    name='Bot', Servers=[], log_path='logs',
    common_maps=[{'server': 'Survival'}, maps.strings],
)
router.info('{{upper(server)}} is open')                                     # SURVIVAL is open

router.info('{{a}}', extra_maps=[{'a': 1}])                                  # add maps for one message
router.info('<red> stays <red>', override_maps=[])                           # replace the route's maps
```

`override_maps` replaces the maps of the route. `common_maps` still apply.

## Your own levels

```python
router.registerLevel('success', '<green>[%hh%:%mm%] DONE ')
router.registerLevel('progress', '<dark_gray>... ', routes=['origin'])
router.registerLevel('alert', '<red>[ALERT] ', file_method='error',
                     routes=['origin', 'filelog', 'destination', 'broadcast'])

router.success('Deployed {{version}}<reset>', version='1.4.0')
```

| Argument | Default | Description |
| --- | --- | --- |
| `name` | required | The level becomes the method `router.<name>()`, in lower case. |
| `prefix` | required | Terminal prefix. |
| `file_method` | by name, else `'info'` | Level in the log file: `'debug'`, `'info'`, `'warning'`, `'error'` or `'critical'`. |
| `routes` | `['origin', 'filelog']` | Where messages go, in this order. |

Registering `info`, `warn` or `error` replaces the built-in level. Names MessageRouter
uses itself, such as `origin` or `logger`, raise `InvalidLevelError`.

`origin()` also takes `level=None` for no prefix, `level='custom', prefix='...'` for a prefix
that is printed exactly as given, and any other text, which is used as the prefix.

## Log files

```text
[14:03:21] [INFO] Backup of nether finished
[14:03:22] [ERROR] Backup failed: disk full
```

- A new file starts every day: `logs/Bot_2025-01-31.log`. Old files are never deleted.
- Further lines of a message are indented, so a message cannot fake a log entry.
- Files are written through Python's `logging`, as the logger called `name`. Two routers with
  the same `name` share that logger: with different folders, every message lands in both.
- With `logging.basicConfig()` in your program, messages also reach the root logger and appear
  twice in the terminal. Set `router.logger.propagate = False` to stop that.

## Buffer

With `buffer_enabled=True`, every line for the terminal is also kept in `router.buffer`, even
while terminal output is off:

```python
router.disableOriginOutput()          # e.g. while a menu is on screen
...
router.enableOriginOutput()
router.buffer.flush()                 # print what was kept, then clear it
```

See [Buffer](utilities-and-errors.md#buffer) for its methods.
