"""Register, login, logout. Session lives in a signed httpOnly cookie."""

import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import User, get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])
hasher = PasswordHasher()

MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 15 * 60
# email -> timestamps of recent failed logins
# TODO: this is in memory, so it resets on restart and each worker has its own copy.
# Needs to go in the DB (or Redis) before running more than one process.
failed_logins: dict[str, list[float]] = {}


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


def user_out(user: User, request: Request) -> dict:
    return {"id": user.id, "email": user.email, "is_demo": user.is_demo, "csrf_token": request.session["csrf"]}


def start_session(request: Request, user: User) -> None:
    request.session.clear()
    request.session["user_id"] = user.id
    request.session["csrf"] = secrets.token_urlsafe(24)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(401, "Not logged in")
    return user


def writer(request: Request, user: User = Depends(current_user)) -> User:
    """For endpoints that change data: checks the CSRF header and blocks the demo account."""
    token = request.headers.get("X-CSRF-Token", "")
    if not secrets.compare_digest(token, request.session.get("csrf", "")):
        raise HTTPException(403, "Bad CSRF token")
    if user.is_demo:
        raise HTTPException(403, "The demo account is read-only")
    return user


@router.post("/register", status_code=201)
def register(body: Credentials, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "That email is already registered")
    user = User(email=email, password_hash=hasher.hash(body.password))
    db.add(user)
    db.commit()
    start_session(request, user)
    return user_out(user, request)


@router.post("/login")
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    cutoff = time.time() - LOCKOUT_SECONDS
    recent = [t for t in failed_logins.get(email, []) if t > cutoff]
    if len(recent) >= MAX_FAILED_LOGINS:
        raise HTTPException(429, "Too many failed logins. Try again in 15 minutes.")

    user = db.scalar(select(User).where(User.email == email))
    try:
        if user is None:
            raise VerifyMismatchError
        hasher.verify(user.password_hash, body.password)
    except VerifyMismatchError:
        failed_logins[email] = recent + [time.time()]
        raise HTTPException(401, "Wrong email or password") from None

    failed_logins.pop(email, None)
    start_session(request, user)
    return user_out(user, request)


@router.post("/logout", status_code=204)
def logout(request: Request):
    request.session.clear()


@router.get("/me")
def me(request: Request, user: User = Depends(current_user)):
    return user_out(user, request)
