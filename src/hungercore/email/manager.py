from jinja2 import Environment, FileSystemLoader
import pathlib
from cloudflare import Cloudflare
from .message import Email

TEMPLATE_DIR = pathlib.Path(__file__).resolve().parent / "email_templates"

class EmailManager:
    '''
    Backend email system.
    Holds API token and account ID.
    Sends emails created by EmailClient.
    '''
    def __init__(self, api_token: str, account_id: str):
        self.client = Cloudflare(api_token=api_token)
        self.account_id = account_id

        # Values are HTML-escaped. Wrap trusted HTML in markupsafe.Markup to insert it as is.
        self.jinja = Environment(
            loader=FileSystemLoader(str(TEMPLATE_DIR)),
            autoescape=True,
            trim_blocks=False,
            lstrip_blocks=False
        )

    def render_template(self, template: str, ctx: dict) -> str:
        tmpl = self.jinja.get_template(f"{template}.html")
        return tmpl.render(**ctx)

    def send_email(self, user, email: Email) -> bool:
        # Render template if needed
        html = email.html
        if email.template and not html:
            html = self.render_template(email.template, email.template_ctx)

        payload = {
            "account_id": self.account_id,
            "from_": {"address": user.address, "name": user.name} if user.name else user.address,
            "to": email.to,
            "subject": email.subject
        }

        if email.text:
            payload["text"] = email.text

        if html:
            payload["html"] = html

        if email.cc:
            payload["cc"] = email.cc

        if email.bcc:
            payload["bcc"] = email.bcc

        resp = self.client.email_sending.send(**payload)
        # Queued mail has been accepted; reporting it as failed would invite duplicate sends.
        return bool(getattr(resp, "delivered", None) or getattr(resp, "queued", None))
