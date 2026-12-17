"""Integration tests for signing in with Google, against a stand-in (contracts/http.md)."""

import re
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.blackboard_helpers import EDITOR
from tests.fake_google import FakeGoogle
from website.app import create_app
from website.blackboard import auth
from website.blackboard.auth import SESSION_COOKIE
from website.config import Settings

_FAILED = "Sign-in didn't finish. Please try again."
_NOT_APPROVED = "That Google account isn't approved to edit this board."


@pytest.fixture
def browser_client(fake_google: FakeGoogle, app: FastAPI) -> TestClient:
    """A signed-out browser."""
    del fake_google
    headers = {"Sec-Fetch-Site": "same-origin"}
    return TestClient(app, base_url="https://testserver", headers=headers, follow_redirects=False)


def _visit_google(client: TestClient) -> str:
    """Start signing in and return the address the fake Google sends the person back to."""
    response = client.get("/blackboard/sign-in")
    assert response.status_code == 302
    return httpx2.get(response.headers["location"], follow_redirects=False).headers["location"]


def _assert_refused(client: TestClient, callback: str, message: str) -> None:
    """Finish signing in and check that it is refused, explained and leaves no cookie."""
    response = client.get(callback)
    assert response.status_code == 303
    assert SESSION_COOKIE not in client.cookies
    html = client.get(response.headers["location"]).text.replace("&#39;", "'")
    assert message in html
    assert 'id="pen-layer"' not in html


def test_approved_person_can_edit(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """An approved person ends up on the board, able to edit; case does not matter."""
    fake_google.email = EDITOR.title()
    response = browser_client.get(_visit_google(browser_client))
    assert response.status_code == 303
    assert response.headers["location"] == "/blackboard"
    html = browser_client.get("/blackboard").text
    assert f"signed in as {EDITOR}" in html
    assert 'id="pen-layer"' in html
    assert browser_client.post("/blackboard/erase-all").status_code == 200


def test_what_google_is_asked_for(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """Only the address is requested, with protection against replayed and stolen codes."""
    browser_client.get(_visit_google(browser_client))
    (query,) = fake_google.requests
    assert query["scope"] == "openid email"
    assert query["response_type"] == "code"
    assert query["redirect_uri"] == "https://testserver/blackboard/sign-in/callback"
    assert query["code_challenge_method"] == "S256"
    assert query["state"]
    assert query["nonce"]
    assert len(fake_google.verifiers[0]) >= 43


def test_cookie_attributes(browser_client: TestClient) -> None:
    """The cookie is limited to the Blackboard, encrypted connections and 7 days."""
    cookie = browser_client.get("/blackboard/sign-in").headers["set-cookie"]
    name, _, attributes = cookie.partition("=")
    assert name == SESSION_COOKIE
    assert {part.strip().lower() for part in attributes.split(";")[1:]} == {
        "path=/blackboard",
        "max-age=604800",
        "httponly",
        "samesite=lax",
        "secure",
    }


def test_unapproved_person(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """Someone not on the list is told so and gets no session."""
    fake_google.email = "other@example.com"
    _assert_refused(browser_client, _visit_google(browser_client), _NOT_APPROVED)


def test_unverified_address(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """An address that Google has not verified proves nothing."""
    fake_google.email_verified = False
    _assert_refused(browser_client, _visit_google(browser_client), _NOT_APPROVED)


def test_cancelled(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """Declining at Google returns to the board."""
    fake_google.cancel = True
    _assert_refused(browser_client, _visit_google(browser_client), _FAILED)


def test_forged_state(browser_client: TestClient) -> None:
    """An answer to someone else's sign-in is refused."""
    callback = _visit_google(browser_client)
    forged = re.sub(r"state=[^&]+", "state=forged", callback)
    _assert_refused(browser_client, forged, _FAILED)


def test_callback_without_signing_in(browser_client: TestClient) -> None:
    """Opening the callback address directly is refused."""
    _assert_refused(browser_client, "/blackboard/sign-in/callback", _FAILED)


def test_google_fails(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """A failure while exchanging the code is reported."""
    fake_google.breaks_token = True
    _assert_refused(browser_client, _visit_google(browser_client), _FAILED)


def test_wrong_audience(browser_client: TestClient, fake_google: FakeGoogle) -> None:
    """A token meant for another site is refused."""
    callback = _visit_google(browser_client)
    fake_google.requests[-1]["client_id"] = "another-site"
    _assert_refused(browser_client, callback, _FAILED)


def test_google_unreachable(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """If Google cannot be reached, the visitor is returned to the board."""
    monkeypatch.setattr(auth, "GOOGLE_DISCOVERY_URL", "http://127.0.0.1:9/none")
    client = TestClient(create_app(settings), follow_redirects=False)
    response = client.get("/blackboard/sign-in")
    assert response.status_code == 303
    assert parse_qs(urlsplit(response.headers["location"]).query) == {"notice": ["sign-in-failed"]}


def test_sign_out(editor_client: TestClient) -> None:
    """Signing out removes the cookie; following a link does not sign anyone out."""
    assert editor_client.get("/blackboard/sign-out").status_code == 405
    assert 'id="pen-layer"' in editor_client.get("/blackboard").text
    response = editor_client.post("/blackboard/sign-out")
    assert response.status_code == 303
    assert 'id="pen-layer"' not in editor_client.get("/blackboard").text


def test_other_pages_never_set_the_cookie(editor_client: TestClient) -> None:
    """Signing in affects the Blackboard only."""
    assert "set-cookie" not in editor_client.get("/about").headers
