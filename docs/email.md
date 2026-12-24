# Email

HungerCore sends email through
[Cloudflare Email Service](https://developers.cloudflare.com/email-service/). You need a Cloudflare
account with a domain set up for Email Sending, its account id, and an API token with the permission
**Email Sending: Edit**. The token can send from every such domain of the account, so keep it secret.

```python
from hungercore.email import EmailClient, EmailManager

manager = EmailManager(api_token='...', account_id='...')
alerts = EmailClient('HungerNet Alerts', 'alerts@example.com', manager)

alerts.send('Disk almost full', text='Survival has 2 GB left.', to='admin@example.com')
```

`EmailManager` is the account. `EmailClient` is a sender, a name and an address: create one per
address you send from, all with the same manager.

## Sending

`send(subject, text=None, html=None, to=None, cc=None, bcc=None, template=None, template_ctx=None)`

| Argument | Description |
| --- | --- |
| `to`, `cc`, `bcc` | a list, or a string with commas: `'alex@example.com, sam@example.com'` |
| `text` | the plain text version |
| `html` | the HTML version |
| `template`, `template_ctx` | HTML from a [template](#templates). Ignored if `html` is set. |

Pass `text`, HTML, or best both: mail programs without HTML show the text. Text is not made from a
template for you.

`send()` returns `True` if Cloudflare delivered or queued the email for at least one recipient, and
`False` if it did for none. A request that fails, for example with a wrong token, raises an error
from the `cloudflare` package:

```python
from cloudflare import CloudflareError

try:
    if not alerts.send('Crash', text='...', to=admins):
        router.warn('Nobody got the email<reset>')
except CloudflareError as error:
    router.error('Email failed: {{error}}<reset>', error=error)
```

`send()` blocks until Cloudflare answers. In asyncio code use
`await asyncio.to_thread(alerts.send, 'Crash', text='...', to=admins)`.

## Templates

Templates are [Jinja](https://jinja.palletsprojects.com/) HTML files, chosen by name without `.html`.
One comes with the package:

| Template | Values |
| --- | --- |
| `restart` | `title`, `heading`, `message`, `button_url`, `button_text`, `footer` |

Its text also has a fixed list: server status updates, crash reports, notifications, alerts. Values you
leave out are empty.

To use your own, add your folder to the manager's Jinja loader. Your templates are looked up first:

```python
from jinja2 import ChoiceLoader, FileSystemLoader

manager.jinja.loader = ChoiceLoader([FileSystemLoader('templates'), manager.jinja.loader])
alerts.send('Survival crashed', to=admins, template='crash', template_ctx={'server': 'Survival'})
```

A name that does not exist raises `jinja2.TemplateNotFound`. `manager.render_template(name, values)`
returns the HTML without sending it.

Values are HTML-escaped, so player names and log lines are safe to pass. Wrap HTML you trust in
`markupsafe.Markup` to insert it as it is. **`html=` is sent unchanged**: escape what you put into it.

## The Email object

`EmailClient.send()` builds an `Email` and hands it to `EmailManager.send_email()`. Do it yourself to
prepare an email once and send it later or several times:

```python
from hungercore.email import Email

email = Email('Weekly report', text='...', to=['alex@example.com'])
manager.send_email(alerts, email)
```
