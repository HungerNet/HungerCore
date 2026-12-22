import asyncio
import requests


class WebhookClient:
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
