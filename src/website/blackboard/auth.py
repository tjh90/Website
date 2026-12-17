"""Who may change the Blackboard, and signing in with Google."""

import time
from collections.abc import Collection, Mapping
from enum import Enum, auto
from typing import Final

from authlib.integrations.starlette_client import OAuth, StarletteOAuth2App
from fastapi import HTTPException, Request

from website.config import Settings, normalise_email

SESSION_COOKIE: Final = "blackboard"
SESSION_PATH: Final = "/blackboard"
SESSION_LIFETIME: Final = 7 * 24 * 60 * 60
"""How long a sign-in lasts, in seconds."""

# Not Final: tests point it at a fake provider.
GOOGLE_DISCOVERY_URL: str = "https://accounts.google.com/.well-known/openid-configuration"


class EditorStatus(Enum):
    """Whether a session may edit the board."""

    APPROVED = auto()
    EXPIRED = auto()
    NOT_SIGNED_IN = auto()


def check_session(
    session: Mapping[str, object], editors: Collection[str], now: float
) -> EditorStatus:
    """Decide whether a session may edit the board.

    The approved list is checked every time, so removing someone takes effect at once.

    Args:
        session: The session data.
        editors: The approved addresses, normalised.
        now: The current Unix time.

    Returns:
        The session's status.
    """
    email, signed_in_at = session.get("email"), session.get("signed_in_at")
    if not isinstance(email, str) or not isinstance(signed_in_at, int) or email not in editors:
        return EditorStatus.NOT_SIGNED_IN
    age = now - signed_in_at
    if age < -1:  # Allow for rounding, but not for a sign-in from the future.
        return EditorStatus.NOT_SIGNED_IN
    return EditorStatus.APPROVED if age <= SESSION_LIFETIME else EditorStatus.EXPIRED


def editor_status(request: Request) -> EditorStatus:
    """Decide whether a request comes from an editor.

    Args:
        request: The current request.

    Returns:
        The status of the request's session; never approved while sign-in is not configured.
    """
    settings: Settings = request.app.state.settings
    if not settings.sign_in_enabled:
        return EditorStatus.NOT_SIGNED_IN
    return check_session(request.session, settings.blackboard_editors, time.time())


def current_editor(request: Request) -> str | None:
    """Get the address of the editor making a request.

    Args:
        request: The current request.

    Returns:
        The editor's address, or ``None`` if the request is not from an editor.
    """
    if editor_status(request) is not EditorStatus.APPROVED:
        return None
    return str(request.session["email"])


def require_same_site(request: Request) -> None:
    """Refuse a change that was not made from this site (FR-021).

    Args:
        request: The current request.

    Raises:
        HTTPException: With status 403, if the request came from elsewhere or does not say.
    """
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site is not None:
        allowed = fetch_site == "same-origin"
    else:  # Older browsers.
        own_origin = f"{request.url.scheme}://{request.url.netloc}"
        allowed = request.headers.get("origin") == own_origin
    if not allowed:
        raise HTTPException(status_code=403, detail="Changes must be made from this site.")


def create_google_client(settings: Settings) -> StarletteOAuth2App | None:
    """Create the client used to sign people in with Google.

    Args:
        settings: The application settings.

    Returns:
        The client, or ``None`` if sign-in is not configured.
    """
    if settings.google_client_secret is None:
        return None
    return OAuth().register(
        "google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        server_metadata_url=GOOGLE_DISCOVERY_URL,
        client_kwargs={"scope": "openid email", "code_challenge_method": "S256"},
    )


def approved_email(claims: Mapping[str, object], editors: Collection[str]) -> str | None:
    """Find which approved address, if any, a Google account belongs to.

    Args:
        claims: The identity details verified by Google.
        editors: The approved addresses, normalised.

    Returns:
        The account's normalised address if Google has verified it and it is approved.
    """
    email = claims.get("email")
    if not isinstance(email, str) or claims.get("email_verified") is not True:
        return None
    normalised = normalise_email(email)
    return normalised if normalised in editors else None
