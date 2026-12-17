"""Shared test fixtures."""

import socket
import threading
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

import httpx2
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page

from tests.blackboard_helpers import session_cookie, sign_in, sign_in_settings
from tests.fake_google import DISCOVERY_PATH, FakeGoogle, create_fake_google
from website.app import create_app
from website.blackboard import auth
from website.blackboard.store import BoardStore
from website.config import Settings

LIVE_REVISION: Final = "0123456789abcdef0123456789abcdef01234567"


@contextmanager
def _serve(app: FastAPI, ready_path: str) -> Generator[str]:
    """Run an application with Uvicorn on a free local port.

    Args:
        app: The application.
        ready_path: A path that answers 200 once the application is up.

    Yields:
        The server's base URL.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10
    while True:
        try:
            if httpx2.get(f"{base_url}{ready_path}", timeout=1).status_code == 200:
                break
        except httpx2.TransportError:
            pass
        if time.monotonic() > deadline:
            msg = "Live server did not start within 10 seconds"
            raise RuntimeError(msg)
        time.sleep(0.05)

    yield base_url

    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="session")
def fake_google_server() -> Iterator[FakeGoogle]:
    """Run the fake Google for the whole session and point new applications at it."""
    state = FakeGoogle()
    with (
        _serve(create_fake_google(state), DISCOVERY_PATH) as url,
        pytest.MonkeyPatch.context() as patch,
    ):
        patch.setattr(auth, "GOOGLE_DISCOVERY_URL", f"{url}{DISCOVERY_PATH}")
        yield state


@pytest.fixture
def fake_google(fake_google_server: FakeGoogle) -> FakeGoogle:
    """The fake Google, with its default behaviour."""
    fake_google_server.reset()
    return fake_google_server


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings with no known revision, one approved editor and a temporary board."""
    return sign_in_settings(tmp_path)


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    """Application under test."""
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """Test client for the application under test."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def board(app: FastAPI) -> BoardStore:
    """The board of the application under test."""
    return app.state.board


@pytest.fixture
def editor_client(app: FastAPI) -> Iterator[TestClient]:
    """Test client signed in as an approved editor, sending the headers of a same-site browser."""
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Sec-Fetch-Site": "same-origin"},
        follow_redirects=False,
    ) as test_client:
        # The cookie jar's name for a host without dots; otherwise signing out would not match it.
        test_client.cookies.set(
            auth.SESSION_COOKIE, session_cookie(), "testserver.local", auth.SESSION_PATH
        )
        yield test_client


@pytest.fixture(scope="session")
def live_app(fake_google_server: FakeGoogle, tmp_path_factory: pytest.TempPathFactory) -> FastAPI:
    """The application run by the live server."""
    del fake_google_server  # Requested only so that the application uses it.
    return create_app(sign_in_settings(tmp_path_factory.mktemp("board"), LIVE_REVISION))


@pytest.fixture(scope="session")
def live_server(live_app: FastAPI) -> Iterator[str]:
    """Run the real application with Uvicorn on a free local port.

    Yields:
        The server's base URL.
    """
    with _serve(live_app, "/healthz") as url:
        yield url


@pytest.fixture(scope="session")
def base_url(live_server: str) -> str:
    """Point pytest-playwright's relative URLs at the live server."""
    return live_server


@pytest.fixture
def live_board(live_app: FastAPI) -> BoardStore:
    """The live server's board, emptied before the test."""
    store: BoardStore = live_app.state.board
    store.clear()
    return store


@pytest.fixture
def editor_page(browser: Browser, base_url: str, live_board: BoardStore) -> Iterator[Page]:
    """A page signed in as an approved editor, tall enough to show the whole board."""
    del live_board  # Requested only so that the board starts empty.
    context = browser.new_context(base_url=base_url, viewport={"width": 1300, "height": 1700})
    sign_in(context)
    yield context.new_page()
    context.close()
