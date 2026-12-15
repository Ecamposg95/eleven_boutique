"""Passwords, opaque sessions, the second login step and the login lockout.

With the second step on, a right password only opens a short "pending" session that is good for
nothing but checking a code (or, for a user without one yet, setting it up). The full session is a
new token issued once the code is right, so the pending token never becomes a real one.
"""

import hashlib
import math
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.api.errors import ApiError
from app.models import AdminSession, AdminUser, LoginAttempt
from app.models.base import utcnow
from app.services.admin import audit, mfa

COOKIE_NAME = "eleven_admin"
SESSION_TTL = timedelta(hours=12)
# Room to open the authenticator app, or to install it and scan the QR the first time.
PENDING_TTL = timedelta(minutes=10)
# Wrong codes before a pending session is dropped and the password is asked again. Each one also
# counts towards the per-email lockout.
MAX_CODE_FAILURES = 5
LOCK_WINDOW = timedelta(minutes=15)
MAX_FAILURES = 5
# Long enough to review an incident; the lockout itself only looks at the last LOCK_WINDOW.
ATTEMPT_RETENTION = timedelta(days=30)
MIN_PASSWORD_LENGTH = 12

_hasher = PasswordHasher()  # Argon2id with the library's current recommended parameters.


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(16))


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def _email_key(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _password_matches(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def _seconds_locked(db: Session, key: str, now: datetime) -> int:
    """0 when not locked. Keyed by email whether or not it exists, so it reveals nothing."""
    window_start = now - LOCK_WINDOW
    last_success = db.scalar(
        select(func.max(LoginAttempt.attempted_at)).where(
            LoginAttempt.email_key == key, LoginAttempt.succeeded.is_(True)
        )
    )
    failures = select(LoginAttempt.attempted_at).where(
        LoginAttempt.email_key == key,
        LoginAttempt.succeeded.is_(False),
        LoginAttempt.attempted_at > window_start,
    )
    if last_success is not None:
        failures = failures.where(LoginAttempt.attempted_at > last_success)
    recent = db.scalars(failures.order_by(LoginAttempt.attempted_at)).all()
    if len(recent) < MAX_FAILURES:
        return 0
    return max(1, math.ceil((recent[0] + LOCK_WINDOW - now).total_seconds()))


Step = Literal["done", "mfa", "enroll"]


@dataclass
class LoginResult:
    user: AdminUser
    token: str  # Raw, never stored.
    step: Step  # "done": full session. Otherwise a pending one, waiting for that step.
    recovery_codes: list[str] = field(default_factory=list)  # Only right after enrolling.


def _too_many_attempts(locked_for: int) -> ApiError:
    return ApiError(
        429,
        "too_many_attempts",
        "Demasiados intentos. Inténtalo más tarde.",
        headers={"Retry-After": str(locked_for)},
    )


def _new_session(db: Session, user: AdminUser, now: datetime, *, pending: bool) -> str:
    token = secrets.token_urlsafe(32)
    ttl = PENDING_TTL if pending else SESSION_TTL
    db.add(
        AdminSession(
            user_id=user.id, token_hash=_token_hash(token), expires_at=now + ttl, mfa_pending=pending
        )
    )
    return token


def _complete_login(db: Session, user: AdminUser, now: datetime, ip: str | None, **detail) -> str:
    """Records the success and opens the full session. The caller commits."""
    user.last_login_at = now
    db.add(LoginAttempt(email_key=_email_key(user.email), succeeded=True, attempted_at=now, ip=ip))
    db.execute(delete(AdminSession).where(AdminSession.expires_at < now))
    token = _new_session(db, user, now, pending=False)
    audit.record(
        db, user, "login", "admin_user", user.id, {key: [None, value] for key, value in detail.items()}
    )
    return token


def login(
    db: Session, email: str, password: str, ip: str | None = None, *, mfa_required: bool = True
) -> LoginResult:
    """Commits, so that failures count."""
    now = utcnow()
    normalized = normalize_email(email)
    key = _email_key(normalized)
    db.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < now - ATTEMPT_RETENTION))

    locked_for = _seconds_locked(db, key, now)
    if locked_for:
        db.commit()
        raise _too_many_attempts(locked_for)

    user = db.scalar(select(AdminUser).where(AdminUser.email == normalized))
    # An unknown email costs the same work as a wrong password.
    matches = _password_matches(user.password_hash if user else _dummy_hash(), password)
    if not (user and matches and user.is_active):
        db.add(LoginAttempt(email_key=key, succeeded=False, attempted_at=now, ip=ip))
        db.commit()
        raise ApiError(401, "invalid_credentials", "Correo o contraseña incorrectos")

    if _hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    if user.totp_enabled_at is not None or mfa_required:
        # The success is recorded only once the second step is done, so the lockout keeps
        # counting wrong codes together with the wrong passwords before them.
        token = _new_session(db, user, now, pending=True)
        db.commit()
        return LoginResult(user, token, "mfa" if user.totp_enabled_at else "enroll")
    token = _complete_login(db, user, now, ip)
    db.commit()
    return LoginResult(user, token, "done")


def find_pending_session(db: Session, token: str | None) -> AdminSession | None:
    """A live pending session (password checked, code still owed)."""
    session = _live_session(db, token)
    return session if session is not None and session.mfa_pending else None


def _check_not_locked(db: Session, user: AdminUser, now: datetime) -> None:
    locked_for = _seconds_locked(db, _email_key(user.email), now)
    if locked_for:
        raise _too_many_attempts(locked_for)


def _wrong_code(db: Session, pending: AdminSession, now: datetime, ip: str | None) -> ApiError:
    """Counts the failure and commits. Too many and the pending session is dropped."""
    pending.failed_codes += 1
    if pending.failed_codes >= MAX_CODE_FAILURES:
        pending.revoked_at = now
    db.add(
        LoginAttempt(email_key=_email_key(pending.user.email), succeeded=False, attempted_at=now, ip=ip)
    )
    db.commit()
    return ApiError(401, "invalid_code", "Código incorrecto")


def verify_code(db: Session, pending: AdminSession, code: str, ip: str | None = None) -> LoginResult:
    """Second step for a user who has it set up: a code from the app or a recovery code."""
    user = pending.user
    if user.totp_enabled_at is None or not user.totp_secret:
        raise ApiError(409, "mfa_not_enabled", "Primero configura la verificación en dos pasos")
    now = utcnow()
    _check_not_locked(db, user, now)

    method = "totp"
    step = mfa.matching_step(user.totp_secret, code, user.totp_last_step)
    if step is not None:
        user.totp_last_step = step
    else:
        remaining = None if mfa.is_totp_shaped(code) else mfa.use_recovery_code(user.recovery_code_hashes, code)
        if remaining is None:
            raise _wrong_code(db, pending, now, ip)
        user.recovery_code_hashes = remaining
        method = "recovery_code"

    db.delete(pending)  # Done with; the full session is a new token.
    token = _complete_login(db, user, now, ip, mfa=method)
    db.commit()
    return LoginResult(user, token, "done")


def start_enrollment(db: Session, pending: AdminSession) -> tuple[str, str]:
    """A fresh secret for a user without the second step. Returns (secret, otpauth URI)."""
    user = pending.user
    if user.totp_enabled_at is not None:
        raise ApiError(409, "mfa_already_enabled", "La verificación en dos pasos ya está configurada")
    user.totp_secret = mfa.new_secret()
    db.commit()
    return user.totp_secret, mfa.provisioning_uri(user.totp_secret, user.email)


def finish_enrollment(db: Session, pending: AdminSession, code: str, ip: str | None = None) -> LoginResult:
    """Turns the second step on with the first code from the app; returns the recovery codes."""
    user = pending.user
    if user.totp_enabled_at is not None or not user.totp_secret:
        raise ApiError(409, "mfa_setup_missing", "Vuelve a empezar la configuración")
    now = utcnow()
    _check_not_locked(db, user, now)
    step = mfa.matching_step(user.totp_secret, code, None)
    if step is None:
        raise _wrong_code(db, pending, now, ip)

    codes = mfa.new_recovery_codes()
    user.totp_enabled_at = now
    user.totp_last_step = step
    user.recovery_code_hashes = [mfa.hash_recovery_code(item) for item in codes]
    audit.record(db, user, "mfa_enabled", "admin_user", user.id)
    db.delete(pending)  # Done with; the full session is a new token.
    token = _complete_login(db, user, now, ip, mfa="totp")
    db.commit()
    return LoginResult(user, token, "done", codes)


def reset_mfa(db: Session, user: AdminUser) -> None:
    """Back to no second step (lost phone). The next login asks to set it up again."""
    user.totp_secret = None
    user.totp_enabled_at = None
    user.totp_last_step = None
    user.recovery_code_hashes = None
    revoke_all_sessions(db, user)


def _live_session(db: Session, token: str | None) -> AdminSession | None:
    if not token:
        return None
    session = db.scalar(
        select(AdminSession)
        .options(joinedload(AdminSession.user))
        .where(AdminSession.token_hash == _token_hash(token))
    )
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= utcnow()
        or not session.user.is_active
    ):
        return None
    return session


def find_session(db: Session, token: str | None) -> AdminSession | None:
    """The full session behind a cookie, if it is live and its user still active."""
    session = _live_session(db, token)
    return session if session is not None and not session.mfa_pending else None


def logout(db: Session, session: AdminSession) -> None:
    session.revoked_at = utcnow()
    audit.record(db, session.user, "logout", "admin_user", session.user_id)
    db.commit()


def revoke_all_sessions(db: Session, user: AdminUser) -> None:
    now = utcnow()
    sessions = db.scalars(
        select(AdminSession).where(
            AdminSession.user_id == user.id, AdminSession.revoked_at.is_(None)
        )
    )
    for session in sessions:
        session.revoked_at = now
