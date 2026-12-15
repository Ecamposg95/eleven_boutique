import io
from functools import lru_cache

from PIL import Image
from sqlalchemy.orm import Session, object_session

from app.models import ROLE_ADMIN, AdminUser
from app.models.base import utcnow
from app.services.admin import mfa
from app.services.admin.auth import hash_password

ORIGIN = {"Origin": "http://localhost:3000"}
PASSWORD = "contrasena-de-prueba-123"
BASE = "/api/v1/admin"
TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


@lru_cache
def _password_hash() -> str:
    return hash_password(PASSWORD)  # Argon2 is slow on purpose; once per test run is enough.


def make_user(
    db: Session, role: str = ROLE_ADMIN, email: str | None = None, *, mfa_enabled: bool = True
) -> AdminUser:
    """With the second step already set up (TOTP_SECRET) unless mfa_enabled=False."""
    user = AdminUser(
        email=email or f"{role}@eleven.example", password_hash=_password_hash(), role=role
    )
    if mfa_enabled:
        user.totp_secret = TOTP_SECRET
        user.totp_enabled_at = utcnow()
    db.add(user)
    db.commit()
    return user


def password_step(client, user: AdminUser):
    return client.post(
        f"{BASE}/auth/login", json={"email": user.email, "password": PASSWORD}, headers=ORIGIN
    )


def current_code() -> str:
    return mfa.code_at(TOTP_SECRET, mfa.current_step())


def login(client, user: AdminUser):
    """Both steps; returns the response that carries the full session cookie."""
    response = password_step(client, user)
    assert response.status_code == 200, response.text
    assert response.json()["step"] == "mfa", response.text
    # A code works once; tests log the same user in several times within one 30 s step.
    db = object_session(user)
    user.totp_last_step = None
    db.commit()
    response = client.post(f"{BASE}/auth/mfa/verify", json={"code": current_code()}, headers=ORIGIN)
    assert response.status_code == 200, response.text
    return response


def image_bytes(fmt: str = "JPEG", size=(32, 24), color=(120, 40, 40), **save) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, format=fmt, **save)
    return output.getvalue()


def upload(client, *files: tuple[str, bytes]):
    return client.post(
        f"{BASE}/media",
        files=[("files", (name, data, "application/octet-stream")) for name, data in files],
        headers=ORIGIN,
    )


def upload_one(client, name: str = "foto.jpg") -> dict:
    response = upload(client, (name, image_bytes()))
    assert response.status_code == 201, response.text
    return response.json()["items"][0]
