"""Unit tests for :mod:`website.config`."""

import logging
from pathlib import Path
from typing import Final

import pytest
from pydantic import ValidationError

from website.config import Settings

_FULL_SHA = "0123456789abcdef0123456789abcdef01234567"
_SIGN_IN: Final = {
    "WEBSITE_GOOGLE_CLIENT_ID": "client-id",
    "WEBSITE_GOOGLE_CLIENT_SECRET": "google-hush",
    "WEBSITE_SESSION_SECRET": "session-hush-session-hush-session-hush",
}


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure ambient environment variables do not leak into settings."""
    monkeypatch.delenv("WEBSITE_REVISION", raising=False)
    monkeypatch.delenv("WEBSITE_REPOSITORY_URL", raising=False)
    for name in ("WEBSITE_DATA_DIR", "WEBSITE_BLACKBOARD_EDITORS", *_SIGN_IN):
        monkeypatch.delenv(name, raising=False)


def test_revision_defaults_to_none() -> None:
    """No revision is configured by default."""
    assert Settings().revision is None


def test_empty_revision_is_none() -> None:
    """An empty revision string is treated as unknown."""
    assert Settings(revision="").revision is None


def test_short_revision_is_normalised_to_lower_case() -> None:
    """A valid short SHA is accepted and lower-cased."""
    assert Settings(revision="ABCDEF1").revision == "abcdef1"


def test_full_revision_is_accepted() -> None:
    """A 40-character SHA is accepted unchanged."""
    assert Settings(revision=_FULL_SHA).revision == _FULL_SHA


@pytest.mark.parametrize("value", ["xyz1234", "abc12", _FULL_SHA + "a"])
def test_invalid_revision_is_ignored_with_warning(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Invalid revisions become ``None`` and log a warning."""
    with caplog.at_level(logging.WARNING, logger="website.config"):
        settings = Settings(revision=value)
    assert settings.revision is None
    assert any("WEBSITE_REVISION" in record.getMessage() for record in caplog.records)


def test_repository_url_default() -> None:
    """The repository URL points at the public source by default."""
    assert str(Settings().repository_url).rstrip("/") == "https://github.com/tjh90/website"


def test_environment_variables_are_honoured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings are read from ``WEBSITE_``-prefixed environment variables."""
    monkeypatch.setenv("WEBSITE_REVISION", "abcdef1")
    monkeypatch.setenv("WEBSITE_REPOSITORY_URL", "https://example.com/repo")
    settings = Settings()
    assert settings.revision == "abcdef1"
    assert str(settings.repository_url).rstrip("/") == "https://example.com/repo"


def test_blackboard_defaults() -> None:
    """Without configuration the board is stored locally and nobody can sign in."""
    settings = Settings()
    assert settings.data_dir == Path("data")
    assert settings.blackboard_editors == frozenset()
    assert not settings.sign_in_enabled


def test_editors_are_split_and_normalised(monkeypatch: pytest.MonkeyPatch) -> None:
    """The approved list is comma-separated; case, spaces and blanks do not matter."""
    monkeypatch.setenv("WEBSITE_BLACKBOARD_EDITORS", " A@Example.com, ,b@example.com ")
    assert Settings().blackboard_editors == {"a@example.com", "b@example.com"}


def test_complete_sign_in_is_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """All three sign-in settings together enable sign-in, and the secrets stay hidden."""
    for name, value in _SIGN_IN.items():
        monkeypatch.setenv(name, value)
    settings = Settings()
    assert settings.sign_in_enabled
    assert "hush" not in repr(settings)


@pytest.mark.parametrize("missing", list(_SIGN_IN))
@pytest.mark.parametrize("blank", [False, True], ids=["unset", "blank"])
def test_partial_sign_in_is_refused(
    monkeypatch: pytest.MonkeyPatch, missing: str, *, blank: bool
) -> None:
    """A half-configured sign-in stops the app, naming what is missing but no secrets."""
    for name, value in _SIGN_IN.items():
        if name != missing:
            monkeypatch.setenv(name, value)
        elif blank:
            monkeypatch.setenv(name, "")
    with pytest.raises(ValidationError, match=missing) as error:
        Settings()
    assert "hush" not in str(error.value)


def test_blank_sign_in_is_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Blank variables, as Compose passes for unset ones, leave sign-in off."""
    for name in _SIGN_IN:
        monkeypatch.setenv(name, "")
    assert not Settings().sign_in_enabled


def test_short_session_secret_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A guessable session secret is refused."""
    for name, value in _SIGN_IN.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("WEBSITE_SESSION_SECRET", "hush" * 7)
    with pytest.raises(ValidationError, match="at least 32 characters") as error:
        Settings()
    assert "hush" not in str(error.value)
