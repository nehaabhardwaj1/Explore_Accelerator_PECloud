# auth.py — user identity from the approuter's forwarded JWT.
#
# The app has no login of its own. In Kyma the SAP Application Router
# authenticates against XSUAA and forwards the token (forwardAuthToken: true),
# so every authenticated request arrives with:
#
#     Authorization: Bearer <JWT>
#
# The signature is NOT verified here, by design: the app is only reachable from
# the approuter (NetworkPolicy explore-accelerator-ingress), and the approuter
# has already validated the token against XSUAA. Re-verifying would mean holding
# XSUAA credentials in the app as well. Nothing here is a security decision —
# the claims are used for attribution and logging only.
#
# Locally there is no approuter and no header, so current_user() returns the
# anonymous user and the app behaves exactly as it did before.
import base64
import binascii
import json
import logging
from typing import Any, Optional

log = logging.getLogger(__name__)

ANONYMOUS = {
    "authenticated": False,
    "email": None,
    "user_name": None,
    "given_name": None,
    "family_name": None,
    "display_name": "Local user",
}


def _decode_segment(segment: str) -> dict:
    """Decode one base64url JWT segment. Raises on anything malformed."""
    padding = "=" * (-len(segment) % 4)
    raw = base64.urlsafe_b64decode(segment + padding)
    return json.loads(raw.decode("utf-8"))


def parse_token(authorization: Optional[str]) -> dict:
    """Pull the user claims out of an Authorization header value."""
    if not authorization:
        return dict(ANONYMOUS)

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return dict(ANONYMOUS)

    parts = token.split(".")
    if len(parts) != 3:
        return dict(ANONYMOUS)

    try:
        claims = _decode_segment(parts[1])
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        # A malformed token is not fatal — the request is already authenticated
        # by the approuter; we just lose the attribution.
        log.warning("Could not decode the forwarded JWT: %s", exc)
        return dict(ANONYMOUS)

    given = claims.get("given_name") or ""
    family = claims.get("family_name") or ""
    display = " ".join(p for p in (given, family) if p).strip()

    return {
        "authenticated": True,
        "email": claims.get("email"),
        "user_name": claims.get("user_name"),
        "given_name": given or None,
        "family_name": family or None,
        "display_name": display or claims.get("email") or claims.get("user_name") or "SAP user",
    }


def current_user(request: Any) -> dict:
    """User claims for a FastAPI/Starlette request."""
    try:
        return parse_token(request.headers.get("authorization"))
    except Exception as exc:  # never let attribution break a request
        log.warning("current_user failed: %s", exc)
        return dict(ANONYMOUS)
