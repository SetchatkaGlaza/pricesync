from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..security import check_credentials, create_token, require_user

router = APIRouter(prefix="/api/auth", tags=["Вход"])


class LoginIn(BaseModel):
    login: str
    password: str


@router.post("/login")
def login(body: LoginIn):
    if not check_credentials(body.login, body.password):
        raise HTTPException(401, "Неверный логин или пароль")
    return {"token": create_token(body.login), "login": body.login}


@router.get("/me")
def me(user: str = Depends(require_user)):
    return {"login": user}
