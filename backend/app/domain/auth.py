from datetime import datetime, timedelta
import hashlib
import os
import uuid
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.domain.entities import AppError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ACCESS_SECRET = os.getenv("JWT_ACCESS_SECRET", "dev-access-secret-change-me")
REFRESH_SECRET = os.getenv("JWT_REFRESH_SECRET", "dev-refresh-secret-change-me")
ACCESS_EXPIRES_MIN = int(os.getenv("JWT_ACCESS_MIN", "15"))
REFRESH_DAYS = int(os.getenv("JWT_REFRESH_DAYS", "7"))

def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def create_access_token(payload: dict) -> str:
    to_encode = payload.copy()
    to_encode.update({
        "exp": datetime.utcnow() + timedelta(minutes=ACCESS_EXPIRES_MIN),
        "typ": "access",
        "jti": uuid.uuid4().hex,  # único por emisión: evita tokens idénticos
    })
    return jwt.encode(to_encode, ACCESS_SECRET, algorithm="HS256")

def create_refresh_token(payload: dict) -> str:
    to_encode = payload.copy()
    to_encode.update({
        "exp": datetime.utcnow() + timedelta(days=REFRESH_DAYS),
        "typ": "refresh",
        "jti": uuid.uuid4().hex,
    })
    return jwt.encode(to_encode, REFRESH_SECRET, algorithm="HS256")

def verify_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, ACCESS_SECRET, algorithms=["HS256"])
    except JWTError:
        raise AppError("AUTH_INVALID_TOKEN", "Token inválido o expirado", 401)

def verify_refresh_token(token: str) -> dict:
    try:
        return jwt.decode(token, REFRESH_SECRET, algorithms=["HS256"])
    except JWTError:
        raise AppError("AUTH_REFRESH_INVALID", "Refresh token inválido", 401)
