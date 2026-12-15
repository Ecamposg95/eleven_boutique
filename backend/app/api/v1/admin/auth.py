import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.api.errors import ApiError
from app.api.v1.admin.deps import CurrentUser, SessionDep
from app.api.v1.deps import DbDep, SettingsDep
from app.config import Settings
from app.models import AdminSession, AdminUser
from app.schemas import admin as schemas
from app.services.admin import auth as auth_service

# uvicorn's own logger: it is the one with a handler, so the line lands in `docker logs`.
logger = logging.getLogger("uvicorn.error")

public = APIRouter(prefix="/auth")
protected = APIRouter(prefix="/auth")


def _me(user: AdminUser) -> schemas.Me:
    return schemas.Me(id=user.id, email=user.email, role=user.role)


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _cookie_options(settings: Settings) -> dict:
    return {
        "key": auth_service.COOKIE_NAME,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.secure_cookies,
        "path": "/",
    }


def _set_session_cookie(response: Response, settings: Settings, result: auth_service.LoginResult) -> None:
    ttl = auth_service.SESSION_TTL if result.step == "done" else auth_service.PENDING_TTL
    response.set_cookie(
        value=result.token, max_age=int(ttl.total_seconds()), **_cookie_options(settings)
    )


def pending_session(request: Request, db: DbDep) -> AdminSession:
    session = auth_service.find_pending_session(db, request.cookies.get(auth_service.COOKIE_NAME))
    if session is None:
        raise ApiError(401, "unauthorized", "Vuelve a escribir tu correo y contraseña")
    return session


PendingDep = Annotated[AdminSession, Depends(pending_session)]


@public.post("/login", response_model=schemas.LoginOut)
def login(
    body: schemas.LoginIn, request: Request, response: Response, db: DbDep, settings: SettingsDep
):
    ip = _ip(request)
    try:
        result = auth_service.login(
            db, body.email, body.password, ip=ip, mfa_required=settings.admin_mfa_required
        )
    except ApiError as error:
        # The email is never logged: a mistyped password often lands in that field.
        logger.warning("admin login rechazado: %s ip=%s", error.code, ip)
        raise
    if result.step == "done":
        logger.info("admin login ok: ip=%s", ip)
    else:
        logger.info("admin contraseña ok, falta %s: ip=%s", result.step, ip)
    _set_session_cookie(response, settings, result)
    return schemas.LoginOut(step=result.step, me=_me(result.user) if result.step == "done" else None)


def _second_step(action, ip: str | None, *args):
    try:
        return action(*args, ip=ip)
    except ApiError as error:
        logger.warning("admin segundo paso rechazado: %s ip=%s", error.code, ip)
        raise


@public.post("/mfa/verify", response_model=schemas.Me)
def verify(
    body: schemas.CodeIn,
    pending: PendingDep,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
):
    ip = _ip(request)
    result = _second_step(auth_service.verify_code, ip, db, pending, body.code)
    logger.info("admin login ok (2 pasos): ip=%s", ip)
    _set_session_cookie(response, settings, result)
    return _me(result.user)


@public.post("/mfa/setup", response_model=schemas.MfaSetupOut)
def setup(pending: PendingDep, db: DbDep):
    secret, uri = auth_service.start_enrollment(db, pending)
    return schemas.MfaSetupOut(secret=secret, otpauth_uri=uri)


@public.post("/mfa/enroll", response_model=schemas.MfaEnrolledOut)
def enroll(
    body: schemas.CodeIn,
    pending: PendingDep,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
):
    ip = _ip(request)
    result = _second_step(auth_service.finish_enrollment, ip, db, pending, body.code)
    logger.info("admin 2 pasos activado y login ok: ip=%s", ip)
    _set_session_cookie(response, settings, result)
    return schemas.MfaEnrolledOut(me=_me(result.user), recovery_codes=result.recovery_codes)


@protected.post("/logout", status_code=204, response_class=Response)
def logout(session: SessionDep, response: Response, db: DbDep, settings: SettingsDep) -> None:
    auth_service.logout(db, session)
    response.delete_cookie(**_cookie_options(settings))


@protected.get("/me", response_model=schemas.Me)
def me(user: CurrentUser):
    return _me(user)
