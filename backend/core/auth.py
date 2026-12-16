"""Authentication utilities: PBKDF2-HMAC-SHA256 password hashing and JWT tokens."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets
from typing import Any, Optional
import urllib.error
import urllib.parse
import urllib.request
import jwt
from jwt import PyJWKClient

from backend.app_config import settings

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
_google_jwks_client: Optional[PyJWKClient] = None


def _get_google_jwks_client() -> PyJWKClient:
    global _google_jwks_client
    if _google_jwks_client is None:
        _google_jwks_client = PyJWKClient(GOOGLE_JWKS_URL)
    return _google_jwks_client


def hash_password(password: str) -> str:
    """Hash a plaintext password using a 16-byte random salt and PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored 'salt$digest' hash in constant time."""
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    computed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return hmac.compare_digest(computed, expected_digest)


def create_access_token(student_id: int, email: str) -> str:
    """Mint a signed HS256 JWT token for an authenticated student."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(student_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=settings.JWT_EXPIRES_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    """Decode and validate an HS256 JWT token; return None if invalid or expired."""
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def verify_google_id_token(id_token: str, expected_client_id: str) -> dict[str, Any]:
    """
    Cryptographically verify a Google Identity Services ID token against Google's
    public JWKS keys, validating signature, audience, issuer, and verified email.
    """
    if not expected_client_id:
        raise ValueError("GOOGLE_CLIENT_ID is not configured on the backend.")
    try:
        signing_key = _get_google_jwks_client().get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=expected_client_id,
            issuer=["accounts.google.com", "https://accounts.google.com"],
            leeway=60,
        )
    except Exception as exc:
        raise ValueError(f"Invalid or expired Google ID token: {exc}") from exc

    if not claims.get("email") or not claims.get("email_verified"):
        raise ValueError("Google account email is missing or not verified.")
    return claims


def verify_google_access_token(access_token: str, expected_client_id: str) -> dict[str, Any]:
    """
    Verify a Google OAuth2 Popup access_token via Google's tokeninfo and userinfo endpoints.
    Checks audience matches expected_client_id and email is verified.
    """
    if not expected_client_id:
        raise ValueError("GOOGLE_CLIENT_ID is not configured on the backend.")
    try:
        tokeninfo_url = f"https://oauth2.googleapis.com/tokeninfo?access_token={urllib.parse.quote(access_token)}"
        with urllib.request.urlopen(tokeninfo_url, timeout=8) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        if info.get("aud") != expected_client_id:
            raise ValueError("Google token client ID mismatch.")

        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            profile = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Google OAuth verification rejected token ({exc.code}).") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Failed verifying Google OAuth token: {exc}") from exc

    if not profile.get("email") or not profile.get("email_verified"):
        raise ValueError("Google account email is missing or not verified.")
    return profile
