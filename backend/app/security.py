from datetime import timedelta
import jwt
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .db import session
from .models import User, now
from .config import JWT_SECRET

passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


def token(user):
    if len(JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET must have at least 32 characters")
    return jwt.encode(
        {
            "sub": user.id,
            "ver": user.token_version,
            "exp": now() + timedelta(hours=1),
            "iat": now(),
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def current(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(session),
):
    try:
        data = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        user = db.get(User, data["sub"])
        if not user or not user.is_active or user.token_version != data["ver"]:
            raise ValueError()
        db.info["actor_id"] = user.id
        return user
    except Exception:
        raise HTTPException(401, "Authentication required")


def roles(*allowed):
    def check(user=Depends(current)):
        if user.role not in allowed:
            raise HTTPException(403, "Insufficient permission")
        return user

    return check


staff = roles("ADMIN", "TECHNICIAN")
admin = roles("ADMIN")
