import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()   # Argon2: slow on purpose, salted
bearer = HTTPBearer()
TOKEN_LIFETIME = timedelta(hours=2)
ALGORITHM = "HS256"


def create_token(admin_id):
    payload = {
        "sub": str(admin_id),
        "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME,
    }
    return jwt.encode(payload, os.environ["SECRET_KEY"], algorithm=ALGORITHM)


def get_current_admin(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    """Add this as a dependency to any endpoint that only you may use."""
    try:
        payload = jwt.decode(creds.credentials, os.environ["SECRET_KEY"], algorithms=[ALGORITHM])
    except jwt.InvalidTokenError:   # edited, fake or expired
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return int(payload["sub"])
