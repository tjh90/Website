"""Shared helpers for Blackboard tests: sign-in settings and signed-in sessions."""

import base64
import json
import time
from pathlib import Path
from typing import Final

from itsdangerous import TimestampSigner
from playwright.sync_api import BrowserContext
from pydantic import SecretStr

from website.blackboard.auth import SESSION_COOKIE, SESSION_PATH
from website.config import Settings

EDITOR: Final = "editor@example.com"
SESSION_SECRET: Final = "test-only-session-secret-0123456789"  # noqa: S105 - not a real secret


def sign_in_settings(data_dir: Path, revision: str | None = None) -> Settings:
    """Make settings with sign-in configured and one approved editor.

    Args:
        data_dir: Where to keep the board.
        revision: The revision to report.

    Returns:
        The settings.
    """
    return Settings(
        revision=revision,
        data_dir=data_dir,
        blackboard_editors=frozenset({EDITOR}),
        google_client_id="test-client",
        google_client_secret=SecretStr("test-client-secret"),
        session_secret=SecretStr(SESSION_SECRET),
    )


def session_cookie(email: str = EDITOR, *, age: int = 0) -> str:
    """Make the cookie of a signed-in person, as the site's session middleware would.

    Args:
        email: The person's address.
        age: How long ago they signed in, in seconds.

    Returns:
        The cookie's value.
    """
    session = {"email": email, "signed_in_at": int(time.time()) - age}
    data = base64.b64encode(json.dumps(session).encode())
    return TimestampSigner(SESSION_SECRET).sign(data).decode()


def cookie_header(email: str = EDITOR, *, age: int = 0) -> dict[str, str]:
    """Make the request header that carries :func:`session_cookie`.

    Args:
        email: The person's address.
        age: How long ago they signed in, in seconds.

    Returns:
        The header.
    """
    return {"Cookie": f"{SESSION_COOKIE}={session_cookie(email, age=age)}"}


def sign_in(context: BrowserContext) -> None:
    """Sign a browser context in as an approved editor.

    Args:
        context: The context to give the session cookie to.
    """
    context.add_cookies(
        [
            {
                "name": SESSION_COOKIE,
                "value": session_cookie(),
                "domain": "127.0.0.1",
                "path": SESSION_PATH,
                "secure": True,
                "httpOnly": True,
                "sameSite": "Lax",
            }
        ]
    )
