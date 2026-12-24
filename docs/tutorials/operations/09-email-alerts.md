# 09 · Email alerts

This builds on [08](08-monitoring.md). You need a Cloudflare account with a domain set up for sending email, its account id,
and an API token with the permission **Email Sending: Edit**. The example runs without them and prints the emails instead.

## What you will build

A crash report: an email with the last log lines, in a template of your own.
Code: [examples/operations/09_email_alerts.py](../../../examples/operations/09_email_alerts.py).

## Step 1: a sender

```python
from hungercore.email import EmailClient, EmailManager

manager = EmailManager(
    api_token=os.environ['CLOUDFLARE_API_TOKEN'],
    account_id=os.environ['CLOUDFLARE_ACCOUNT_ID'],
)
alerts = EmailClient('HungerNet Alerts', 'alerts@example.com', manager)
```

The manager is the account, a client is one sender. A second address is one more line:
`EmailClient('HungerNet News', 'news@example.com', manager)`.

## Step 2: send text

```python
alerts.send('Disk almost full', text='Survival has 2 GB left.', to='alex@example.com, sam@example.com')
```

## Step 3: use a template

```python
alerts.send(
    'Survival restarts at 04:00 AM',
    to='alex@example.com',
    text='Survival restarts at 04:00 AM.',
    template='restart',
    template_ctx={
        'title': 'Restart',
        'heading': 'Survival is restarting',
        'message': 'The server restarts at 04:00 AM.',
        'button_url': 'https://status.example.com',
        'button_text': 'Server status',
        'footer': 'You get this email because you are an admin.',
    },
)
```

`restart` comes with HungerCore. `text` is for mail programs that do not show HTML.

## Step 4: write your own

Save this as `templates/crash.html`:

```html
<h1>{{ server }} crashed</h1>
<p>The last lines of the log:</p>
<pre>{{ log }}</pre>
```

```python
from jinja2 import ChoiceLoader, FileSystemLoader

manager.jinja.loader = ChoiceLoader([FileSystemLoader('templates'), manager.jinja.loader])
```

Now `template='crash'` finds your file, and `template='restart'` still works.

## Complete program

```python
import os
import sys

from cloudflare import CloudflareError
from jinja2 import ChoiceLoader, FileSystemLoader

from hungercore import MessageRouter
from hungercore.email import EmailClient, EmailManager

ADMINS = ['alex@example.com', 'sam@example.com']

router = MessageRouter(name='Alerts', Servers=[], log_path='logs')

manager = EmailManager(
    api_token=os.environ['CLOUDFLARE_API_TOKEN'],
    account_id=os.environ['CLOUDFLARE_ACCOUNT_ID'],
)
manager.jinja.loader = ChoiceLoader([FileSystemLoader('templates'), manager.jinja.loader])
alerts = EmailClient('HungerNet Alerts', 'alerts@example.com', manager)


def reportCrash(server, log):
    try:
        sent = alerts.send(
            f'{server} crashed',
            to=ADMINS,
            text=f'The last lines of the log:\n\n{log}',
            template='crash',
            template_ctx={'server': server, 'log': log},
        )
    except CloudflareError as error:
        router.error('Email failed: {{error}}<reset>', error=error)
        return
    if sent:
        router.info('Told {{count}} admins about the crash<reset>', count=len(ADMINS))
    else:
        router.warn('Cloudflare delivered the email to nobody<reset>')


with open(sys.argv[1], encoding='utf-8') as file:        # python crash.py path/to/latest.log
    reportCrash('Survival', ''.join(file.readlines()[-20:]))
```

## How it works

- Values are HTML-escaped. `<Steve>` in a log line shows up as `<Steve>`, and a player cannot put a link or an image into your
  email. That is only true for templates: `html=` is sent exactly as you pass it.
- These are Jinja templates (`{{ server }}`), not the MapRes ones of the router. The spaces are fine here.
- `send()` returns `True` when Cloudflare delivered **or queued** the email for at least one recipient. Do not send it again
  because it was only queued.
- `send()` blocks. Call it from a normal webhook handler, or with `asyncio.to_thread()`.

## Next

[10 · Capstone: restart service](10-restart-service.md).
