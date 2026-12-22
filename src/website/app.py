"""Application factory and middleware."""

from os import PathLike, stat_result
from pathlib import Path
from typing import Final

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from website import routes
from website.blackboard import import_routes
from website.blackboard import routes as blackboard_routes
from website.blackboard.auth import (
    SESSION_COOKIE,
    SESSION_LIFETIME,
    SESSION_PATH,
    create_google_client,
)
from website.blackboard.previews import Previews
from website.blackboard.store import DATABASE_NAME, BoardStore
from website.blackboard.view import BoardView
from website.config import Settings, get_settings
from website.content import NOT_FOUND_TITLE
from website.templating import render

_STATIC_DIR: Final = Path(__file__).parent / "static"

SECURITY_HEADERS: Final[dict[str, str]] = {
    # `blob:` lets the import page show a photo from the visitor's device before it is uploaded. It
    # is on every page because in-place navigation keeps the policy of the first page loaded.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' blob:; style-src 'self'; script-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


class _CurrentStaticFiles(StaticFiles):
    """Static files that browsers check for updates each time they use their own copy.

    Otherwise browsers choose how long to keep a file, and may show an updated page with old styles
    or scripts. A file that has not changed is not sent again.
    """

    def file_response(
        self,
        full_path: str | PathLike[str],
        stat_result: stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        """Respond with a file, or say that the browser's copy is current.

        Args:
            full_path: Where the file is.
            stat_result: The file's size and times.
            scope: The ASGI connection scope.
            status_code: HTTP status code.

        Returns:
            The response.
        """
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["Cache-Control"] = "no-cache"
        return response


class SecurityHeadersMiddleware:
    """Pure ASGI middleware that adds security headers to every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap an ASGI application.

        Args:
            app: The application to wrap.
        """
        self.app = app
        self._headers = [(k.lower().encode(), v.encode()) for k, v in SECURITY_HEADERS.items()]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle an ASGI call, adding headers to HTTP response starts.

        Args:
            scope: The ASGI connection scope.
            receive: The ASGI receive channel.
            send: The ASGI send channel.
        """
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *self._headers]
            await send(message)

        await self.app(scope, receive, send_with_headers)


async def _handle_http_exception(request: Request, exc: Exception) -> Response:
    """Render a site-styled page for 404s and defer to FastAPI for other errors.

    Args:
        request: The request that failed.
        exc: The raised HTTP exception.

    Returns:
        The error response.
    """
    if not isinstance(exc, StarletteHTTPException):  # Only registered for HTTP exceptions.
        raise exc
    if exc.status_code == 404:
        return render(
            request, "not_found.html", {"not_found_title": NOT_FOUND_TITLE}, status_code=404
        )
    return await http_exception_handler(request, exc)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the website application.

    Args:
        settings: Settings to use; defaults to those loaded from the environment.

    Returns:
        The configured FastAPI application.
    """
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    settings = settings or get_settings()
    app.state.settings = settings
    app.state.board = BoardStore(settings.data_dir / DATABASE_NAME)
    app.state.board_view = BoardView(app.state.board)
    app.state.previews = Previews()
    app.state.google = create_google_client(settings)
    app.mount("/static", _CurrentStaticFiles(directory=_STATIC_DIR), name="static")
    app.include_router(routes.router)
    app.include_router(blackboard_routes.router)
    app.include_router(import_routes.router)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    if settings.session_secret is not None:
        # Limited to the Blackboard, so other pages never set or receive the cookie.
        app.add_middleware(
            SessionMiddleware,
            secret_key=settings.session_secret.get_secret_value(),
            session_cookie=SESSION_COOKIE,
            path=SESSION_PATH,
            max_age=SESSION_LIFETIME,
            same_site="lax",
            https_only=True,
        )
    app.add_middleware(SecurityHeadersMiddleware)
    return app
