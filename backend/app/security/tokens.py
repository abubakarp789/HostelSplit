import hashlib
import hmac
import secrets
import string

_SHORT_ID_ALPHABET = string.ascii_letters + string.digits


def generate_short_id(length: int = 12) -> str:
    """Return a URL-safe random alphanumeric short ID."""
    return "".join(secrets.choice(_SHORT_ID_ALPHABET) for _ in range(length))


def generate_capability_token() -> str:
    """Return a cryptographically random 32-byte URL-safe capability token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a raw capability token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_token(raw_token: str, expected_hash: str) -> bool:
    """Compare a supplied token's SHA-256 digest in constant time."""
    if not raw_token or not expected_hash:
        return False
    return hmac.compare_digest(hash_token(raw_token), expected_hash)
