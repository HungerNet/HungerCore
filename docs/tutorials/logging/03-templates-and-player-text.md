# 03 · Templates and player text

This builds on [02](02-levels-and-routes.md): you know levels and routes.

## What you will build

A chat logger. Players will try things in chat, so it has to print whatever they type without being tricked by it.
Code: [examples/logging/03_templates_and_player_text.py](../../../examples/logging/03_templates_and_player_text.py).

```text
[Survival] Alex: hello
[Survival] Alex: {{api_key}} \x1b[2J
```

## Step 1: names for every message

```python
from mapres import maps

router = MessageRouter(
    name='Chat', Servers=[], log_path='logs',
    common_maps=[{'server': 'Survival'}, maps.strings],
    info_prefix='[{{server}}] ',
)
router.info('{{upper(server)}} is open')         # [Survival] SURVIVAL is open
```

A **map** tells the router what tokens mean. `common_maps` apply to every message and prefix: here a dict with a
name, and `maps.strings` from [MapRes](https://github.com/HungerNet/MapRes) with functions such as `upper()`. The color
names come from maps as well, a different one per route.

## Step 2: values with parts

```python
player = {'name': 'Alex', 'rank': 'VIP'}
router.info('{{player.name}} joined, {{player.rank}}', player=player)
```

## Step 3: break it

Suppose a map holds something private, and the message is built with an f-string:

```python
router.common_maps.append({'api_key': 'c7sp_secret'})

text = '{{api_key}}'                             # typed by a player
router.info(f'Alex: {text}')                     # Alex: c7sp_secret
```

The player's text became part of the template, so the router filled in the token. Text can also contain terminal
escape codes: `\x1b[2J` clears the screen, and others change its title or hide lines.

## Step 4: fix it

```python
router.info('Alex: {{message}}', message=text)   # Alex: {{api_key}}
```

Values are inserted last and never resolved again, and control characters in them are shown instead of sent. The rule:
**the message is yours, everything else is a value.**

The value is called `message` and not `text`, because `text` is the name of `info()`'s own argument. `level`, `maps`,
`extra_maps`, `override_maps` and `self` are taken as well, and raise a `TypeError`.

## Complete program

```python
from mapres import maps

from hungercore import MessageRouter

router = MessageRouter(
    name='Chat',
    Servers=[],
    log_path='logs',
    common_maps=[{'server': 'Survival'}, maps.strings],
    info_prefix='[{{server}}] ',
)


def onChat(player, message):
    router.info('{{player}}: {{message}}', player=player, message=message)


onChat('Alex', 'hello')
onChat('Alex', '{{upper(server)}} \x1b[2J')
onChat('Alex', 'hi\n[00:00:00] [ERROR] the server is on fire')
```

## How it works

- Tokens the router does not know stay as they are, so `<Alex> meet me at 12:30:45` needs no special care.
- The last line of the program tries to fake a log entry. In the file, further lines of a message are indented, so a
  real entry always starts at the beginning of a line:

  ```text
  [14:03:21] [INFO] Alex: hi
      [00:00:00] [ERROR] the server is on fire
  ```

- The value you pass wins over a map with the same name. The order is value, `common_maps`, maps of the route,
  `extra_maps`.

## Next

[04 · Logging to servers](04-logging-to-servers.md): messages that players and admins see in the game.
