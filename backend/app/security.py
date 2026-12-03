"""Аутентификация администратора по JWT (логин и пароль задаются в .env)."""
from __future__ import annotations

import hmac
import time

import jwt
from fastapi import Header, HTTPException, Query

from .config import settings

TTL = 7 * 24 * 3600


def check_credentials(login: str, password: str) -> bool:
    return hmac.compare_digest(login, settings.admin_login) and hmac.compare_digest(password, settings.admin_password)


def create_token(login: str) -> str:
    return jwt.encode({"sub": login, "exp": int(time.time()) + TTL}, settings.secret_key, algorithm="HS256")


def require_user(authorization: str | None = Header(None), access_token: str | None = Query(None)) -> str:
    raw = access_token
    if authorization and authorization.lower().startswith("bearer "):
        raw = authorization[7:]
    if not raw:
        raise HTTPException(401, "Требуется вход")
    try:
        return jwt.decode(raw, settings.secret_key, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Сессия истекла, войдите снова") from None
