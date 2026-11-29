import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import User

secret = os.environ["SECRET_KEY"]
if len(secret) < 32:
    raise ValueError("SECRET_KEY must have at least 32 characters")

bearer = HTTPBearer(auto_error=False)


def get_db():
    with SessionLocal() as session:
        yield session


DB = Annotated[Session, Depends(get_db)]


def issue_token(user: User) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(hours=8)
    return jwt.encode({"sub": str(user.id), "exp": expiry}, secret, algorithm="HS256")


def password_matches(password: str, password_hash: str) -> bool:
    encoded = password.encode()
    return len(encoded) <= 72 and bcrypt.checkpw(encoded, password_hash.encode())


def current_user(
    db: DB, auth: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if auth:
        try:
            claims = jwt.decode(auth.credentials, secret, algorithms=["HS256"], options={"require": ["sub", "exp"]})
            user = db.get(User, int(claims["sub"]))
            if user:
                return user
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Sign in to continue", headers={"WWW-Authenticate": "Bearer"})


CurrentUser = Annotated[User, Depends(current_user)]
