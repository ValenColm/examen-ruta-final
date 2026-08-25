import uuid
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.datastructures import MutableHeaders


class CorrelationMiddleware:
    """ASGI puro (no BaseHTTPMiddleware) para compatibilidad con asyncpg."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        cid = None
        for name, value in scope.get("headers", []):
            if name == b"x-correlation-id":
                cid = value.decode("latin-1")
                break
        if not cid:
            cid = str(uuid.uuid4())

        state = scope.setdefault("state", {})
        state["correlation_id"] = cid

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.append("x-correlation-id", cid)
            await send(message)

        await self.app(scope, receive, send_wrapper)
