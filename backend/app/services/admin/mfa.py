"""Second login step: TOTP (RFC 6238, the codes of Google Authenticator, 1Password, Authy...) and
one-time recovery codes. Standard library only.

The secret is stored as is: on its own it opens nothing, because the password (Argon2) is still
needed, and the API's database is reachable only by its own role.
"""

import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
from urllib.parse import quote, urlencode

ISSUER = "Eleven Boutique"
STEP = 30  # Seconds per code.
DIGITS = 6
DRIFT = 1  # Steps accepted on each side, for a phone clock a little off.
RECOVERY_CODES = 10
_RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # No 0/o, 1/l/i.
_TOTP = re.compile(r"\d{6}")


def new_secret() -> str:
    """160 bits, base32 without padding: what authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def provisioning_uri(secret: str, email: str) -> str:
    label = quote(f"{ISSUER}:{email}")
    query = urlencode({"secret": secret, "issuer": ISSUER, "digits": DIGITS, "period": STEP})
    return f"otpauth://totp/{label}?{query}"


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP)


def code_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def normalize_code(code: str) -> str:
    return re.sub(r"[\s-]", "", code).casefold()


def is_totp_shaped(code: str) -> bool:
    return bool(_TOTP.fullmatch(normalize_code(code)))


def matching_step(secret: str, code: str, last_step: int | None, now: float | None = None) -> int | None:
    """The step the code belongs to, or None. A step at or before `last_step` was already used."""
    code = normalize_code(code)
    if not _TOTP.fullmatch(code):
        return None
    step = current_step(now)
    found = None
    # Every candidate is compared, so timing does not tell which step matched.
    for candidate in range(step - DRIFT, step + DRIFT + 1):
        if hmac.compare_digest(code_at(secret, candidate), code) and found is None:
            found = candidate
    if found is None or (last_step is not None and found <= last_step):
        return None
    return found


def new_recovery_codes() -> list[str]:
    """xxxxx-xxxxx: 50 bits each, against a lockout of 5 tries per 15 minutes."""
    def one() -> str:
        chars = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(10))
        return f"{chars[:5]}-{chars[5:]}"

    return [one() for _ in range(RECOVERY_CODES)]


def hash_recovery_code(code: str) -> str:
    return hashlib.sha256(normalize_code(code).encode()).hexdigest()


def use_recovery_code(hashes: list[str] | None, code: str) -> list[str] | None:
    """The remaining hashes if the code was one of them, else None."""
    if not hashes:
        return None
    digest = hash_recovery_code(code)
    matches = [stored for stored in hashes if hmac.compare_digest(stored, digest)]
    if not matches:
        return None
    return [stored for stored in hashes if stored != digest]
