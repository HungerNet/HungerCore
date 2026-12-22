from __future__ import annotations

import asyncio
from urllib.parse import urlsplit

import requests


class WebhookClient:
    # passed to requests: True, or a CA file to verify the server against
    _verify: bool | str = True

    def __init__(self, url: str, token: str, timeout: int = 5):
        self.url = url
        self.token = token
        self.timeout = timeout

    def send(self, event: str, **ctx):
        return self._send({'event': event, **ctx})

    def _send(self, payload):
        # requests forwards custom headers when it follows a redirect, which
        # would hand the token to whichever host the redirect points at.
        resp = requests.post(
            self.url,
            json=payload,
            headers={'x-webhook-token': self.token},
            timeout=self.timeout,
            allow_redirects=False,
            verify=self._verify,
        )
        resp.raise_for_status()
        if 300 <= resp.status_code < 400:
            raise requests.HTTPError(
                f"Webhook redirected to {resp.headers.get('location')!r}; use the final URL instead.",
                response=resp,
            )
        return resp.json()


class AsyncWebhookClient(WebhookClient):
    async def send(self, event: str, **ctx):
        return await asyncio.to_thread(self._send, {'event': event, **ctx})


class HTTPSWebhookClient(WebhookClient):
    '''
    WebhookClient that only sends over HTTPS and always verifies the server.

    caFile: CA (or self-signed) certificate to trust instead of the public CAs
    '''
    def __init__(self, url: str, token: str, timeout: int = 5, caFile: str | None = None):
        super().__init__(url, token, timeout)
        self._verify = str(caFile) if caFile else True
        self._requireHttps()

    def _requireHttps(self):
        if urlsplit(self.url).scheme.lower() != 'https':
            raise ValueError('url must start with https://')

    def _send(self, payload):
        # url can be reassigned, so check it before every send
        self._requireHttps()
        return super()._send(payload)


class AsyncHTTPSWebhookClient(AsyncWebhookClient, HTTPSWebhookClient):
    '''HTTPSWebhookClient with an async ``send``.'''
