'''
Example 9: send emails, from text, from the packaged template and from your own.

    python examples/operations/09_email_alerts.py

Without settings nothing is sent: a stand-in for Cloudflare prints what would be. To
send for real, set CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, MAIL_FROM and MAIL_TO.

What you will see:
    - EmailManager (the account) and EmailClient (a sender)
    - the packaged "restart" template, and one from your own folder
    - values being escaped in HTML
'''
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

from jinja2 import ChoiceLoader, FileSystemLoader

from hungercore.email import EmailClient, EmailManager


class DemoCloudflare:
    '''Prints emails instead of sending them.'''

    def __init__(self):
        self.email_sending = SimpleNamespace(send=self.send)

    def send(self, **email):
        print(f'to {", ".join(email["to"])}: {email["subject"]}')
        print(f'  text: {email.get("text", "-")}')
        print(f'  html: {len(email.get("html", ""))} characters')
        return SimpleNamespace(delivered=email['to'], queued=[])


manager = EmailManager(
    api_token=os.environ.get('CLOUDFLARE_API_TOKEN', 'not-a-real-token'),
    account_id=os.environ.get('CLOUDFLARE_ACCOUNT_ID', 'not-a-real-account'),
)
if 'CLOUDFLARE_API_TOKEN' not in os.environ:
    manager.client = DemoCloudflare()

alerts = EmailClient('HungerNet Alerts', os.environ.get('MAIL_FROM', 'alerts@example.com'), manager)
admins = os.environ.get('MAIL_TO', 'alex@example.com, sam@example.com')      # a list works too

# 1. plain text
assert alerts.send('Disk almost full', text='Survival has 2 GB left.', to=admins)

# 2. the packaged template, with a text version for mail programs without HTML
assert alerts.send(
    'Survival restarts at 04:00 AM',
    to=admins,
    text='Survival restarts at 04:00 AM.',
    template='restart',
    template_ctx={
        'title': 'Restart',
        'heading': 'Survival is restarting',
        'message': 'The server restarts at 04:00 AM and is back a few minutes later.',
        'button_url': 'https://status.example.com',
        'button_text': 'Server status',
        'footer': 'You get this email because you are an admin.',
    },
)

# 3. a template of your own: look in your folder first, then in the packaged one
folder = Path(tempfile.mkdtemp())
(folder / 'crash.html').write_text('<h1>{{ server }} crashed</h1>\n<pre>{{ log }}</pre>\n', encoding='utf-8')
manager.jinja.loader = ChoiceLoader([FileSystemLoader(str(folder)), manager.jinja.loader])

crash = {'server': 'Survival', 'log': '<Steve> placed a block that crashed the server'}
assert alerts.send('Survival crashed', to=admins, template='crash', template_ctx=crash)

html = manager.render_template('crash', crash)
print(html)
assert '&lt;Steve&gt;' in html                # shown as text, never read as HTML
