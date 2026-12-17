"""A minimal OpenID Connect provider that stands in for Google in tests."""

import time
from dataclasses import dataclass, field
from typing import Annotated, Final
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from joserfc import jwt
from joserfc.jwk import RSAKey

DISCOVERY_PATH: Final = "/.well-known/openid-configuration"


@dataclass
class FakeGoogle:
    """The provider's behaviour and what it has been sent.

    Attributes:
        email: Address of the person signing in.
        email_verified: Whether the provider has verified the address.
        cancel: Whether the person declines to sign in.
        breaks_token: Whether the provider fails when exchanging the code.
        requests: Parameters of each authorisation request, oldest first.
        verifiers: PKCE verifier of each token request, oldest first.
    """

    email: str = "editor@example.com"
    email_verified: bool = True
    cancel: bool = False
    breaks_token: bool = False
    requests: list[dict[str, str]] = field(default_factory=list)
    verifiers: list[str] = field(default_factory=list)

    def reset(self) -> None:
        """Return to the defaults and forget earlier requests."""
        vars(self).update(vars(FakeGoogle()))


def create_fake_google(state: FakeGoogle) -> FastAPI:
    """Create the provider.

    Args:
        state: Controls the provider and records what it is sent.

    Returns:
        The application to serve.
    """
    app = FastAPI()
    key = RSAKey.generate_key(2048, {"kid": "test"}, private=True)

    @app.get(DISCOVERY_PATH)
    def discovery(request: Request) -> dict[str, object]:
        base = str(request.base_url).rstrip("/")
        return {
            "issuer": base,
            "authorization_endpoint": f"{base}/authorise",
            "token_endpoint": f"{base}/token",
            "jwks_uri": f"{base}/keys",
            "id_token_signing_alg_values_supported": ["RS256"],
        }

    @app.get("/keys")
    def keys() -> dict[str, object]:
        return {"keys": [key.as_dict(private=False)]}

    @app.get("/authorise")
    def authorise(request: Request) -> RedirectResponse:
        query = dict(request.query_params)
        state.requests.append(query)
        result = {"error": "access_denied"} if state.cancel else {"code": "test-code"}
        target = urlencode({**result, "state": query["state"]})
        return RedirectResponse(f"{query['redirect_uri']}?{target}")

    @app.post("/token")
    def token(request: Request, code_verifier: Annotated[str, Form()] = "") -> dict[str, object]:
        state.verifiers.append(code_verifier)
        if state.breaks_token:
            return {"error": "server_error"}
        query = state.requests[-1]
        now = int(time.time())
        claims = {
            "iss": str(request.base_url).rstrip("/"),
            "aud": query["client_id"],
            "sub": "1",
            "iat": now,
            "exp": now + 60,
            "nonce": query["nonce"],
            "email": state.email,
            "email_verified": state.email_verified,
        }
        return {
            "access_token": "unused",
            "token_type": "Bearer",
            "expires_in": 60,
            "id_token": jwt.encode({"alg": "RS256", "kid": "test"}, claims, key),
        }

    return app
