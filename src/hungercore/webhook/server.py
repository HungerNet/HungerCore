import hmac
import inspect
import ssl
from typing import Callable, Optional

import uvicorn
from fastapi import FastAPI, Request, HTTPException

class WebhookServer:
    def __init__(self, port: int, token: str, host: str = "0.0.0.0", logLevel: str = "info"):
        # An empty token would let unauthenticated requests through.
        if not isinstance(token, str) or not token:
            raise ValueError('token must be a non-empty string')

        self.port = port
        self.token = token
        self.host = host
        self.logLevel = logLevel

        # no public API docs
        self.app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        self._server = None

        # routing tables
        self._endpointHandlers: dict[str, Callable] = {}
        self._eventHandlers: dict[str, Callable] = {}

    def _authorized(self, request: Request) -> bool:
        provided = request.headers.get('x-webhook-token')
        if not provided or not self.token:
            return False
        return hmac.compare_digest(provided.encode(), self.token.encode())

    @staticmethod
    async def _call(handler: Callable, *args):
        # handlers may be sync or async
        result = handler(*args)
        if inspect.isawaitable(result):
            await result

    def addEndpoint(self, path: str, handler: Callable):
        # register endpoint; the route looks its handler up, so adding a path again replaces it
        registered = path in self._endpointHandlers
        self._endpointHandlers[path] = handler
        if registered:
            return

        @self.app.post(path)
        async def _endpoint(request: Request):
            if not self._authorized(request):
                raise HTTPException(status_code=401, detail="invalid token")

            try:
                data = await request.json()
            except (ValueError, RecursionError):
                raise HTTPException(status_code=400, detail="invalid JSON")
            if not isinstance(data, dict):
                raise HTTPException(status_code=400, detail="body must be a JSON object")

            event = data.get("event") or ""
            if not isinstance(event, str):
                raise HTTPException(status_code=400, detail="event must be a string")
            event = event.lower()

            # endpoint handler
            await self._call(self._endpointHandlers[path], event, data)

            # event handler
            if event in self._eventHandlers:
                await self._call(self._eventHandlers[event], data)

            return {"status": "ok"}

    def addHandler(self, event: str, handler: Callable):
        # register event handler
        self._eventHandlers[event.lower()] = handler

    def _serverOptions(self) -> dict:
        # extra uvicorn options, for subclasses
        return {}

    async def start(self):
        config = uvicorn.Config(
            self.app,
            host=self.host,
            port=self.port,
            log_level=self.logLevel,
            **self._serverOptions()
        )
        self._server = uvicorn.Server(config)
        await self._server.serve()

    async def stop(self):
        # stop server
        if self._server:
            self._server.should_exit = True


class HTTPSWebhookServer(WebhookServer):
    '''
    WebhookServer over HTTPS. Used the same way, plus a certificate.

    certFile: PEM certificate, including any intermediates (e.g. fullchain.pem)
    keyFile: PEM private key; not needed if certFile contains it
    keyPassword: password of the private key, if it is encrypted

    The certificate is read when the server starts, so restart it after a renewal.
    '''
    # TLS 1.2 ciphers; TLS 1.3 has its own, which are always available
    CIPHERS = 'ECDHE+AESGCM:ECDHE+CHACHA20'

    def __init__(
        self,
        port: int,
        token: str,
        certFile: str,
        keyFile: Optional[str] = None,
        keyPassword: Optional[str] = None,
        host: str = "0.0.0.0",
        logLevel: str = "info",
    ):
        super().__init__(port=port, token=token, host=host, logLevel=logLevel)
        self.certFile = certFile
        self.keyFile = keyFile
        self.keyPassword = keyPassword

        # Fail here rather than in start() if the files are missing, do not match or
        # need a password. Without the callback, OpenSSL would prompt for one and hang.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certFile, keyFile, lambda: keyPassword or '')

    def _serverOptions(self) -> dict:
        return {
            'ssl_certfile': self.certFile,
            'ssl_keyfile': self.keyFile,
            'ssl_keyfile_password': self.keyPassword,
            'ssl_ciphers': self.CIPHERS,
        }
