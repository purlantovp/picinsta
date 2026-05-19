import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import settings

_ALGORITHM = "HS256"
_TOKEN_EXPIRE_HOURS = 24 * 7  # 1 week

_bearer = HTTPBearer()


def verify_credentials(username: str, password: str) -> bool:
    ok_user = secrets.compare_digest(username, settings.auth_username)
    ok_pass = secrets.compare_digest(password, settings.auth_password)
    return ok_user and ok_pass


def create_token() -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=_TOKEN_EXPIRE_HOURS)
    return jwt.encode({"exp": expire}, settings.jwt_secret, algorithm=_ALGORITHM)


def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
) -> None:
    try:
        jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
