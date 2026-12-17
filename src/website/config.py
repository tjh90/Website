"""Runtime configuration."""

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Final, Self

from pydantic import HttpUrl, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_LOGGER: Final = logging.getLogger(__name__)
_REVISION_PATTERN: Final = re.compile(r"^[0-9a-f]{7,40}$")
_MIN_SESSION_SECRET_LENGTH: Final = 32


def normalise_email(address: str) -> str:
    """Put an email address in the form used to compare editors.

    Args:
        address: The address as typed or received.

    Returns:
        The address trimmed and case-folded.
    """
    return address.strip().casefold()


class Settings(BaseSettings):
    """Application settings, read from ``WEBSITE_``-prefixed environment variables.

    Attributes:
        revision: Git revision the running site was built from, or ``None`` if unknown.
        repository_url: Public source repository of the site.
        data_dir: Directory holding the Blackboard's database.
        blackboard_editors: Email addresses approved to edit the Blackboard.
        google_client_id: Google OAuth client ID.
        google_client_secret: Google OAuth client secret.
        session_secret: Key that signs the Blackboard's session cookie.
    """

    # Errors must not repeat their input, which may be a secret or an editor's address.
    model_config = SettingsConfigDict(env_prefix="WEBSITE_", hide_input_in_errors=True)

    revision: str | None = None
    repository_url: HttpUrl = HttpUrl("https://github.com/tjh90/website")
    data_dir: Path = Path("data")
    # NoDecode: a comma-separated list rather than the JSON pydantic-settings expects by default.
    blackboard_editors: Annotated[frozenset[str], NoDecode] = frozenset()
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    session_secret: SecretStr | None = None

    @field_validator("revision", mode="before")
    @classmethod
    def _validate_revision(cls, value: object) -> str | None:
        """Normalise the revision, discarding values that are not a hex SHA.

        Args:
            value: Raw revision value.

        Returns:
            The lower-cased revision, or ``None`` if empty or invalid.
        """
        if value is None:
            return None
        text = str(value).strip().lower()
        if not text:
            return None
        if not _REVISION_PATTERN.fullmatch(text):
            _LOGGER.warning("Ignoring invalid WEBSITE_REVISION value %r", value)
            return None
        return text

    @field_validator("blackboard_editors", mode="before")
    @classmethod
    def _split_editors(cls, value: object) -> object:
        """Split a comma-separated list of addresses.

        Args:
            value: Raw value.

        Returns:
            The normalised addresses, or the value unchanged if it is not a string.
        """
        if not isinstance(value, str):
            return value
        return frozenset(filter(None, map(normalise_email, value.split(","))))

    @field_validator("google_client_id", "google_client_secret", "session_secret", mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        """Treat a blank variable, as Compose passes for an unset one, as not set.

        Args:
            value: Raw value.

        Returns:
            ``None`` for a blank string, otherwise the value unchanged.
        """
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("session_secret")
    @classmethod
    def _require_long_secret(cls, value: SecretStr | None) -> SecretStr | None:
        """Refuse a session secret that is short enough to guess.

        Args:
            value: The secret, if set.

        Returns:
            The secret unchanged.

        Raises:
            ValueError: If the secret is too short.
        """
        if value is not None and len(value.get_secret_value()) < _MIN_SESSION_SECRET_LENGTH:
            msg = f"must be at least {_MIN_SESSION_SECRET_LENGTH} characters"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def _require_complete_sign_in(self) -> Self:
        """Refuse a half-configured sign-in, which would otherwise fail only when used.

        Returns:
            The settings unchanged.

        Raises:
            ValueError: If some but not all of the sign-in settings are set.
        """
        values = {
            "WEBSITE_GOOGLE_CLIENT_ID": self.google_client_id,
            "WEBSITE_GOOGLE_CLIENT_SECRET": self.google_client_secret,
            "WEBSITE_SESSION_SECRET": self.session_secret,
        }
        missing = [name for name, value in values.items() if value is None]
        if missing and len(missing) < len(values):
            msg = f"Blackboard sign-in is only partly configured; also set {', '.join(missing)}"
            raise ValueError(msg)
        return self

    @property
    def sign_in_enabled(self) -> bool:
        """Whether people can sign in to edit the Blackboard."""
        return self.session_secret is not None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loaded once from the environment.

    Returns:
        The cached settings instance.
    """
    return Settings()
