import logging

from fastapi import APIRouter, Request, Response

from app.api.errors import ApiError

from app.api.v1.admin.deps import CurrentUser, SessionDep
from app.api.v1.deps import DbDep, SettingsDep
from app.config import Settings
from app.models import AdminUser
from app.schemas import admin as schemas
from app.services.admin import auth as auth_service

# uvicorn's own logger: it is the one with a handler, so the line lands in `docker logs`.
logger = logging.getLogger("uvicorn.error")

public = APIRouter(prefix="/auth")
protected = APIRouter(prefix="/auth")


def _me(user: AdminUser) -> schemas.Me:
    return schemas.Me(id=user.id, email=user.email, role=user.role)


def _cookie_options(settings: Settings) -> dict:
    return {
        "key": auth_service.COOKIE_NAME,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.secure_cookies,
        "path": "/",
    }


@public.post("/login", response_model=schemas.Me)
def login(
    body: schemas.LoginIn, request: Request, response: Response, db: DbDep, settings: SettingsDep
):
    ip = request.client.host if request.client else None
    try:
        user, token = auth_service.login(db, body.email, body.password, ip=ip)
    except ApiError as error:
        # The email is never logged: a mistyped password often lands in that field.
        logger.warning("admin login rechazado: %s ip=%s", error.code, ip)
        raise
    logger.info("admin login ok: ip=%s", ip)
    response.set_cookie(
        value=token,
        max_age=int(auth_service.SESSION_TTL.total_seconds()),
        **_cookie_options(settings),
    )
    return _me(user)


@protected.post("/logout", status_code=204, response_class=Response)
def logout(session: SessionDep, response: Response, db: DbDep, settings: SettingsDep) -> None:
    auth_service.logout(db, session)
    response.delete_cookie(**_cookie_options(settings))


@protected.get("/me", response_model=schemas.Me)
def me(user: CurrentUser):
    return _me(user)
