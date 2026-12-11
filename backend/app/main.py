import time
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from . import models as m
from .core import Base, engine, SessionLocal, hash_password, ADMIN_EMAIL, ADMIN_PASSWORD, CORS_ORIGINS, BONUS_USD
from .routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    for attempt in range(15):  # ждём готовности БД в облаке
        try:
            Base.metadata.create_all(engine)
            break
        except Exception:
            if attempt == 14:
                raise
            time.sleep(2)
    with SessionLocal() as db:
        if not db.scalar(select(m.User).where(m.User.email == ADMIN_EMAIL)):
            u = m.User(email=ADMIN_EMAIL, password_hash=hash_password(ADMIN_PASSWORD), role="admin")
            u.account = m.Account(usd=BONUS_USD * 100, asset=0)
            db.add(u); db.commit()
    yield

app = FastAPI(title="P2P Sandbox", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
