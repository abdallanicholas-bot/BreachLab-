"""Boundary shared by every API route, including unknown routes."""
import re
import secrets

from starlette.concurrency import run_in_threadpool
from .accounts import identify
from .storage import actor

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BYTES = 2 * 1024 * 1024
HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
        "form-action 'none'; object-src 'none'; frame-ancestors 'none'"
    ),
}


class LocalBoundary:
    def __init__(self, app: ASGIApp, key: str, path, operator_name="Local analyst"):
        self.operator_name = operator_name
        self.path = path
        self.app = app
        self.expected = f"Bearer {key}".encode("ascii")

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def respond(message: Message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(HEADERS)
            await send(message)

        async def refuse(status: int, reason: str):
            await JSONResponse({"detail": reason}, status)(scope, receive, respond)

        headers = Headers(scope=scope)
        host = headers.get("host", "")
        if not re.fullmatch(r"(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?", host):
            return await refuse(403, "Unknown local host.")
        if "origin" in headers and headers["origin"] != "http://" + host:
            return await refuse(403, "Open BreachLab from its local address.")

        # Only the application shell and its static assets are public.
        path = scope["path"]
        if path == "/" or path.startswith("/assets/"):
            return await self.app(scope, receive, respond)
        supplied = headers.get("authorization", "").encode("latin1")
        name, role = self.operator_name, "analyst"
        operator = secrets.compare_digest(supplied, self.expected)
        if not operator:
            account = None
            if self.path is not None and supplied.startswith(b"Bearer bl_") and len(supplied) == 53:
                account = await run_in_threadpool(identify, self.path, supplied[7:])
            if not account:
                return await refuse(401, "Use a valid account key or the current launch key.")
            name, role = account
        if role == "reviewer" and (scope["method"] != "GET" or not re.fullmatch(
                r"/api/(workspace|cases/[0-9a-f]{32}/report)", path)):
            return await refuse(403, "Reviewer access is restricted to reports.")
        scope.setdefault("state", {}).update(name=name, role=role, operator=operator)
        marker = actor.set(name)
        try:
            return await self.dispatch(scope, receive, respond, refuse)
        finally:
            actor.reset(marker)

    async def dispatch(self, scope, receive, respond, refuse):

        if scope["method"] in ("POST", "PUT", "PATCH"):
            # Enforce the actual size even for streaming or chunked bodies. Cap
            # memory before handing anything to JSON validation or a parser.
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                if len(body) + len(message["body"]) > MAX_BYTES:
                    return await refuse(413, "The request exceeds 2 MiB.")
                body.extend(message["body"])
                if not message.get("more_body"):
                    break

            delivered = False

            async def buffered():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            return await self.app(scope, buffered, respond)
        await self.app(scope, receive, respond)
