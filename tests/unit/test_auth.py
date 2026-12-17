"""Unit tests for :mod:`website.blackboard.auth`."""

from typing import Final

import pytest
from fastapi import HTTPException, Request

from website.blackboard.auth import (
    SESSION_LIFETIME,
    EditorStatus,
    approved_email,
    check_session,
    require_same_site,
)

_NOW: Final = 1_800_000_000
_EDITORS: Final = frozenset({"a@example.com"})


def _session(email: object = "a@example.com", signed_in_at: object = _NOW) -> dict[str, object]:
    """Build session data."""
    return {"email": email, "signed_in_at": signed_in_at}


@pytest.mark.parametrize(
    ("session", "expected"),
    [
        (_session(), EditorStatus.APPROVED),
        (_session(signed_in_at=_NOW - SESSION_LIFETIME), EditorStatus.APPROVED),
        (_session(signed_in_at=_NOW - SESSION_LIFETIME - 1), EditorStatus.EXPIRED),
        (_session(email="b@example.com"), EditorStatus.NOT_SIGNED_IN),
        (_session(signed_in_at=_NOW + 3600), EditorStatus.NOT_SIGNED_IN),
        ({}, EditorStatus.NOT_SIGNED_IN),
        ({"email": "a@example.com"}, EditorStatus.NOT_SIGNED_IN),
        (_session(email=7), EditorStatus.NOT_SIGNED_IN),
        (_session(signed_in_at="soon"), EditorStatus.NOT_SIGNED_IN),
    ],
)
def test_check_session(session: dict[str, object], expected: EditorStatus) -> None:
    """Editing needs an address still on the list and a sign-in at most 7 days old."""
    assert check_session(session, _EDITORS, _NOW) is expected


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ({"email": "a@example.com", "email_verified": True}, "a@example.com"),
        ({"email": " A@Example.COM", "email_verified": True}, "a@example.com"),
        ({"email": "b@example.com", "email_verified": True}, None),
        ({"email": "a@example.com", "email_verified": False}, None),
        ({"email": "a@example.com", "email_verified": "false"}, None),
        ({"email": "a@example.com"}, None),
        ({"email_verified": True}, None),
    ],
)
def test_approved_email(claims: dict[str, object], expected: str | None) -> None:
    """Only a verified address on the list is approved, whatever its case."""
    assert approved_email(claims, _EDITORS) == expected


def _request(headers: dict[str, str]) -> Request:
    """Build a POST to https://site.example with the given headers."""
    return Request(
        {
            "type": "http",
            "method": "POST",
            "scheme": "https",
            "path": "/blackboard/items",
            "query_string": b"",
            "server": ("site.example", 443),
            "headers": [
                (b"host", b"site.example"),
                *((k.encode(), v.encode()) for k, v in headers.items()),
            ],
        }
    )


@pytest.mark.parametrize(
    "headers",
    [
        {"sec-fetch-site": "same-origin"},
        {"sec-fetch-site": "same-origin", "origin": "https://site.example"},
        {"origin": "https://site.example"},
    ],
)
def test_own_requests_are_allowed(headers: dict[str, str]) -> None:
    """Changes made from the site itself pass."""
    require_same_site(_request(headers))


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},
        {"sec-fetch-site": "none"},
        {"sec-fetch-site": "cross-site", "origin": "https://site.example"},
        {"origin": "https://evil.example"},
        {"origin": "http://site.example"},
        {"origin": "null"},
    ],
)
def test_other_requests_are_refused(headers: dict[str, str]) -> None:
    """Changes from other sites, or of unknown origin, are refused (FR-021)."""
    with pytest.raises(HTTPException) as error:
        require_same_site(_request(headers))
    assert error.value.status_code == 403
