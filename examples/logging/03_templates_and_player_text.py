'''
Example 3: templates, maps, and why player text is passed as a value.

    python examples/logging/03_templates_and_player_text.py

What you will see:
    - names every message can use, from common_maps
    - a function from a MapRes map
    - what happens to a hostile chat message, passed the wrong way and the right way
'''
import tempfile

from mapres import maps

from hungercore import MessageRouter

router = MessageRouter(
    name='Chat',
    Servers=[],
    log_path=tempfile.mkdtemp(),
    common_maps=[{'server': 'Survival', 'api_key': 'c7sp_secret'}, maps.strings],
    info_prefix='[{{server}}] ',
)

router.info('{{upper(server)}} is open')                # [Survival] SURVIVAL is open
router.info('{{player.name}} joined, {{player.rank}}', player={'name': 'Alex', 'rank': 'VIP'})

# Text that only looks like a template is safe to log: unknown tokens stay as they are.
router.info('<Alex> meet me at 12:30:45')

# A player types this in chat: a token, and an escape code that clears the terminal.
message = '{{api_key}} \x1b[2J'

# WRONG: the player's text becomes part of the template, so the token is resolved.
# (The escape code is left out here, because it really would clear your terminal.)
wrong = router.filelog(f'Alex: {message[:11]}')
print(f'as part of the message: {wrong}')               # Alex: c7sp_secret

# RIGHT: as a value it stays text, and the escape code is shown instead of run.
right = router.filelog('Alex: {{message}}', message=message)
print(f'as a value:             {right}')               # Alex: {{api_key}} \x1b[2J

assert wrong == 'Alex: c7sp_secret'
assert right == 'Alex: {{api_key}} \\x1b[2J'
