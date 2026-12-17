"""Integration tests for vendored static assets."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

import website

HTMX_VERSION = "4.0.1"


def test_htmx_is_served(client: TestClient) -> None:
    """The pinned htmx release is served from the site's static files (research R4)."""
    response = client.get("/static/js/htmx.min.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert f'version="{HTMX_VERSION}"' in response.text


def test_rock_salt_font_is_served(client: TestClient) -> None:
    """The self-hosted Rock Salt font is served with a font media type (research R8)."""
    response = client.get("/static/fonts/rock-salt-latin-400-normal.woff2")
    assert response.status_code == 200
    assert response.headers["content-type"] == "font/woff2"


def test_licence_files_are_linked_and_served(client: TestClient) -> None:
    """Every licence file kept with the site is linked from the About page (constitution VI)."""
    directory = Path(website.__file__).parent / "static" / "licences"
    files = {f"/static/licences/{path.name}" for path in directory.iterdir()}
    links = re.findall(r'<a href="(/static/[^"]+)" hx-boost="false">', client.get("/about").text)
    assert files
    assert sorted(links) == sorted(files)
    for link in links:
        response = client.get(link)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/plain")
