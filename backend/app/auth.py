import hashlib
import hmac
import secrets
import time

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel

from app.config import ADMIN_PASSWORD_HASH  # "só:hash" alakban, a .env-ből

router = APIRouter(prefix="/api/auth")

SESSIONS = {}      # token -> lejárati időpont; szerver-újraindításkor törlődik
TTL = 12 * 3600    # egy bejelentkezés 12 óráig él


def _hash(password: str, salt_hex: str) -> str:
    # PBKDF2: lassú, sózott hash, így a jelszó sosem szövegként van tárolva
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000).hex()


def _verify(password: str) -> bool:
    salt, good = ADMIN_PASSWORD_HASH.split(":")
    # compare_digest: állandó idejű összehasonlítás, nem szivárog információ az időzítésből
    return hmac.compare_digest(_hash(password, salt), good)


def is_admin(session) -> bool:
    exp = SESSIONS.get(session)
    return bool(exp and exp > time.time())


def require_admin(session: str | None = Cookie(default=None)):
    """Függőség: bármelyik végpontra rátéve csak bejelentkezett adminnak enged."""
    if not is_admin(session):
        raise HTTPException(401, "Admin bejelentkezés szükséges")


class Login(BaseModel):
    password: str


@router.post("/login")
def login(body: Login, response: Response):
    if not _verify(body.password):
        time.sleep(1)  # lassítja a találgatást
        raise HTTPException(401, "Hibás jelszó")
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = time.time() + TTL
    # httponly: a JS nem olvashatja, samesite=strict: más oldalról nem küldhető el
    response.set_cookie("session", token, httponly=True, samesite="strict", max_age=TTL)
    return {"admin": True}


@router.post("/logout")
def logout(response: Response, session: str | None = Cookie(default=None)):
    SESSIONS.pop(session, None)
    response.delete_cookie("session")
    return {"admin": False}


@router.get("/me")
def me(session: str | None = Cookie(default=None)):
    return {"admin": is_admin(session)}
