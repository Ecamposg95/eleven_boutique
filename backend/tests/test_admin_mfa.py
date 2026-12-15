"""Second login step: TOTP and recovery codes."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.api.ratelimit import RateLimiter
from app.models import AdminSession, AuditLog, LoginAttempt
from app.models.base import utcnow
from app.services.admin import auth, mfa
from app.services.admin.auth import COOKIE_NAME
from tests.admin_helpers import (
    BASE,
    ORIGIN,
    TOTP_SECRET,
    current_code,
    login,
    make_user,
    password_step,
)


@pytest.fixture
def client(public_client):
    return public_client


def verify(client, code: str):
    return client.post(f"{BASE}/auth/mfa/verify", json={"code": code}, headers=ORIGIN)


def set_cookie_header(response) -> str:
    return next(v for k, v in response.headers.multi_items() if k == "set-cookie")


# --- TOTP itself -----------------------------------------------------------------------


def test_totp_matches_the_rfc_6238_vectors():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # base32 of "12345678901234567890"
    assert mfa.code_at(secret, 59 // 30) == "287082"
    assert mfa.code_at(secret, 1111111109 // 30) == "081804"
    assert mfa.code_at(secret, 2000000000 // 30) == "279037"


def test_codes_one_step_off_are_accepted_and_used_ones_are_not():
    now = 1_700_000_000.0
    step = mfa.current_step(now)
    for offset in (-1, 0, 1):
        code = mfa.code_at(TOTP_SECRET, step + offset)
        assert mfa.matching_step(TOTP_SECRET, code, None, now) == step + offset
    assert mfa.matching_step(TOTP_SECRET, mfa.code_at(TOTP_SECRET, step + 2), None, now) is None
    assert mfa.matching_step(TOTP_SECRET, mfa.code_at(TOTP_SECRET, step), step, now) is None
    assert mfa.matching_step(TOTP_SECRET, "12345", None, now) is None


def test_provisioning_uri_names_the_issuer_and_the_account():
    uri = mfa.provisioning_uri("ABC", "ana@eleven.example")
    assert uri.startswith("otpauth://totp/Eleven%20Boutique%3Aana%40eleven.example?")
    assert "secret=ABC" in uri and "issuer=Eleven+Boutique" in uri


# --- The password alone ----------------------------------------------------------------


def test_the_password_alone_opens_nothing(db, client):
    user = make_user(db)
    response = password_step(client, user)
    assert response.status_code == 200
    assert response.json() == {"step": "mfa", "me": None}
    assert "max-age=600" in set_cookie_header(response).casefold()
    assert client.get(f"{BASE}/auth/me").status_code == 401
    assert client.get(f"{BASE}/settings").status_code == 401
    assert client.post(f"{BASE}/auth/logout", headers=ORIGIN).status_code == 401
    # Nor does it count as a success for the lockout.
    assert db.scalars(select(LoginAttempt.succeeded)).all() == []


def test_right_code_gives_a_new_full_session(db, client):
    user = make_user(db)
    pending_token = password_step(client, user).cookies[COOKIE_NAME]
    response = verify(client, current_code())
    assert response.status_code == 200
    assert response.json()["email"] == user.email
    assert "max-age=43200" in set_cookie_header(response).casefold()
    full_token = response.cookies[COOKIE_NAME]
    assert full_token != pending_token
    assert client.get(f"{BASE}/auth/me").status_code == 200
    sessions = db.scalars(select(AdminSession)).all()
    assert [session.mfa_pending for session in sessions] == [False]
    entry = db.scalar(select(AuditLog).where(AuditLog.operation == "login"))
    assert entry.changes == {"mfa": [None, "totp"]}


def test_a_code_works_only_once(db, client):
    user = make_user(db)
    code = current_code()
    password_step(client, user)
    assert verify(client, code).status_code == 200
    client.cookies.clear()
    password_step(client, user)
    reused = verify(client, code)
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "invalid_code"


def test_full_session_cannot_be_used_as_a_pending_one(db, client):
    login(client, make_user(db))
    assert verify(client, current_code()).status_code == 401


def test_code_without_password_step_is_rejected(client):
    response = verify(client, current_code())
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_pending_session_expires(db, client):
    user = make_user(db)
    password_step(client, user)
    pending = db.scalar(select(AdminSession))
    pending.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert verify(client, current_code()).status_code == 401


def test_wrong_codes_drop_the_pending_session_and_lock_the_email(db, client):
    user = make_user(db)
    password_step(client, user)
    for _ in range(auth.MAX_CODE_FAILURES):
        response = verify(client, "000000" if current_code() != "000000" else "111111")
        assert response.json()["error"]["code"] == "invalid_code"
    # The pending session is gone: even the right code needs the password again.
    assert verify(client, current_code()).json()["error"]["code"] == "unauthorized"
    # And the wrong codes count as failed logins for this email.
    assert password_step(client, user).status_code == 429


def test_recovery_code_works_once_and_is_stored_hashed(db, client):
    user = make_user(db)
    codes = mfa.new_recovery_codes()
    user.recovery_code_hashes = [mfa.hash_recovery_code(code) for code in codes]
    db.commit()
    password_step(client, user)
    assert verify(client, codes[3].upper()).status_code == 200
    db.refresh(user)
    assert len(user.recovery_code_hashes) == 9
    assert all(code not in str(user.recovery_code_hashes) for code in codes)
    entry = db.scalar(select(AuditLog).where(AuditLog.operation == "login"))
    assert entry.changes == {"mfa": [None, "recovery_code"]}
    client.cookies.clear()
    password_step(client, user)
    assert verify(client, codes[3]).status_code == 401


# --- Setting it up ---------------------------------------------------------------------


def test_user_without_second_step_must_set_it_up(db, client):
    user = make_user(db, mfa_enabled=False)
    response = password_step(client, user)
    assert response.json() == {"step": "enroll", "me": None}
    assert client.get(f"{BASE}/auth/me").status_code == 401
    assert verify(client, "123456").json()["error"]["code"] == "mfa_not_enabled"

    setup = client.post(f"{BASE}/auth/mfa/setup", headers=ORIGIN)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["otpauth_uri"].startswith("otpauth://totp/")
    assert f"secret={secret}" in setup.json()["otpauth_uri"]

    wrong = client.post(f"{BASE}/auth/mfa/enroll", json={"code": "abcdef"}, headers=ORIGIN)
    assert wrong.json()["error"]["code"] == "invalid_code"
    code = mfa.code_at(secret, mfa.current_step())
    done = client.post(f"{BASE}/auth/mfa/enroll", json={"code": code}, headers=ORIGIN)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["me"]["email"] == user.email
    assert len(body["recovery_codes"]) == mfa.RECOVERY_CODES
    assert client.get(f"{BASE}/auth/me").status_code == 200

    db.refresh(user)
    assert user.totp_enabled_at is not None
    assert len(user.recovery_code_hashes) == mfa.RECOVERY_CODES
    assert {"mfa_enabled", "login"} <= set(db.scalars(select(AuditLog.operation)).all())
    # From now on the password leads to the code, not to a new setup.
    client.cookies.clear()
    assert password_step(client, user).json()["step"] == "mfa"
    assert client.post(f"{BASE}/auth/mfa/setup", headers=ORIGIN).status_code == 409


def test_enroll_needs_setup_first(db, client):
    password_step(client, make_user(db, mfa_enabled=False))
    response = client.post(f"{BASE}/auth/mfa/enroll", json={"code": "123456"}, headers=ORIGIN)
    assert response.status_code == 409


def test_second_step_can_be_turned_off_for_local_work(db, make_client):
    client = make_client(admin_mfa_required=False)
    user = make_user(db, mfa_enabled=False)
    response = password_step(client, user)
    assert response.json()["step"] == "done"
    assert response.json()["me"]["email"] == user.email
    assert client.get(f"{BASE}/auth/me").status_code == 200
    # Someone who set it up is still asked for it.
    assert password_step(client, make_user(db, email="otra@eleven.example")).json()["step"] == "mfa"


def test_reset_clears_the_second_step_and_closes_sessions(db, client):
    user = make_user(db)
    login(client, user)
    auth.reset_mfa(db, user)
    db.commit()
    assert client.get(f"{BASE}/auth/me").status_code == 401
    assert user.totp_secret is None and user.totp_enabled_at is None
    assert password_step(client, user).json()["step"] == "enroll"


def test_second_step_has_its_own_rate_limit():
    limiter = RateLimiter(clock=lambda: 0.0)
    path = "/api/v1/admin/auth/mfa/verify"
    assert all(limiter.retry_after("POST", path, "187.190.1.7") == 0 for _ in range(10))
    assert limiter.retry_after("POST", path, "187.190.1.7") > 0
    assert limiter.retry_after("POST", path, "201.141.2.9") == 0
