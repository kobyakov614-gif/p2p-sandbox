import os, hmac, hashlib, secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

_url = os.getenv("DATABASE_URL", "postgresql://sandbox:sandbox@localhost:5432/sandbox")
if _url.startswith("postgres://"):
    _url = _url.replace("postgres://", "postgresql://", 1)
DATABASE_URL = _url.replace("postgresql://", "postgresql+psycopg2://", 1) if "+psycopg2" not in _url else _url
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
TOKEN_TTL_MIN = int(os.getenv("TOKEN_TTL_MIN", "720"))
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@sandbox.local").lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
BONUS_USD = Decimal(os.getenv("SIGNUP_BONUS_USD", "1000"))
BONUS_SBX = Decimal(os.getenv("SIGNUP_BONUS_SBX", "100"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

def hash_password(pw: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${h}"

def verify_password(pw: str, stored: str) -> bool:
    salt, h = stored.split("$", 1)
    cand = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(cand, h)

def make_token(uid: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MIN)
    return jwt.encode({"sub": str(uid), "exp": exp}, SECRET_KEY, algorithm="HS256")

def decode_token(tok: str):
    try:
        return int(jwt.decode(tok, SECRET_KEY, algorithms=["HS256"])["sub"])
    except Exception:
        return None
