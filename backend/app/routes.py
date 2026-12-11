from decimal import Decimal
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from sqlalchemy import select, func
from . import models as m, schemas as s
from .core import (SessionLocal, hash_password, verify_password, make_token, decode_token,
                   BONUS_USD, BONUS_SBX)

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)
CENT = Decimal("0.01")

def db_dep():
    with SessionLocal() as db:
        yield db

def user_dep(cred=Depends(bearer), db=Depends(db_dep)):
    uid = decode_token(cred.credentials) if cred else None
    u = db.get(m.User, uid) if uid else None
    if not u or not u.is_active:
        raise HTTPException(401, "Войдите в аккаунт")
    return u

def admin_dep(u=Depends(user_dep)):
    if u.role != "admin":
        raise HTTPException(403, "Нужны права администратора")
    return u

def user_dict(u):
    a = u.account
    return dict(id=u.id, email=u.email, role=u.role, is_active=u.is_active, created_at=u.created_at,
                usd=a.usd, usd_locked=a.usd_locked, asset=a.asset, asset_locked=a.asset_locked)

def log(db, uid, kind, usd=0, asset=0, note=""):
    db.add(m.Txn(user_id=uid, kind=kind, usd=usd, asset=asset, note=note))

def lock_accounts(db, *uids):
    return {uid: db.execute(select(m.Account).where(m.Account.user_id == uid).with_for_update()).scalar_one()
            for uid in sorted(set(uids))}

@router.get("/health")
def health():
    return {"status": "ok"}

# ---------- auth ----------
@router.post("/auth/register", response_model=s.Token)
def register(b: s.Creds, db=Depends(db_dep)):
    email = b.email.lower().strip()
    if db.scalar(select(m.User).where(m.User.email == email)):
        raise HTTPException(409, "Этот email уже зарегистрирован")
    u = m.User(email=email, password_hash=hash_password(b.password))
    u.account = m.Account(usd=BONUS_USD, asset=BONUS_SBX)
    db.add(u); db.flush()
    log(db, u.id, "bonus", BONUS_USD, BONUS_SBX, "Стартовый тестовый бонус")
    db.commit()
    return {"access_token": make_token(u.id)}

@router.post("/auth/login", response_model=s.Token)
def login(b: s.Creds, db=Depends(db_dep)):
    u = db.scalar(select(m.User).where(m.User.email == b.email.lower().strip()))
    if not u or not verify_password(b.password, u.password_hash):
        raise HTTPException(401, "Неверный email или пароль")
    if not u.is_active:
        raise HTTPException(403, "Аккаунт заблокирован")
    return {"access_token": make_token(u.id)}

@router.get("/me")
def me(u=Depends(user_dep)):
    return user_dict(u)

# ---------- test wallet ----------
@router.post("/account/deposit")
def deposit(b: s.Amount, u=Depends(user_dep), db=Depends(db_dep)):
    acc = lock_accounts(db, u.id)[u.id]
    acc.usd += b.amount
    log(db, u.id, "deposit", b.amount, 0, "Тестовое пополнение")
    db.commit()
    return user_dict(u)

@router.post("/account/withdraw")
def withdraw(b: s.Amount, u=Depends(user_dep), db=Depends(db_dep)):
    acc = lock_accounts(db, u.id)[u.id]
    if acc.usd < b.amount:
        raise HTTPException(400, "Недостаточно свободных USD")
    acc.usd -= b.amount
    log(db, u.id, "withdraw", -b.amount, 0, "Тестовый вывод")
    db.commit()
    return user_dict(u)

# ---------- orders ----------
@router.get("/orders", response_model=list[s.OrderOut])
def market(side: str | None = None, u=Depends(user_dep), db=Depends(db_dep)):
    q = select(m.Order).where(m.Order.status == "open").order_by(m.Order.id.desc()).limit(200)
    if side in ("buy", "sell"):
        q = q.where(m.Order.side == side)
    return db.scalars(q).all()

@router.get("/orders/mine", response_model=list[s.OrderOut])
def my_orders(u=Depends(user_dep), db=Depends(db_dep)):
    q = select(m.Order).where((m.Order.user_id == u.id) | (m.Order.taker_id == u.id)).order_by(m.Order.id.desc()).limit(200)
    return db.scalars(q).all()

@router.post("/orders", response_model=s.OrderOut)
def create_order(b: s.OrderIn, u=Depends(user_dep), db=Depends(db_dep)):
    total = (b.amount * b.price).quantize(CENT)
    if total <= 0:
        raise HTTPException(400, "Слишком маленькая сумма заявки")
    acc = lock_accounts(db, u.id)[u.id]
    if b.side == "buy":
        if acc.usd < total:
            raise HTTPException(400, "Недостаточно USD для заявки")
        acc.usd -= total; acc.usd_locked += total
    else:
        if acc.asset < b.amount:
            raise HTTPException(400, "Недостаточно SBX для заявки")
        acc.asset -= b.amount; acc.asset_locked += b.amount
    o = m.Order(user_id=u.id, side=b.side, amount=b.amount, price=b.price, total=total)
    db.add(o); db.commit(); db.refresh(o)
    return o

def open_order(db, oid):
    o = db.execute(select(m.Order).where(m.Order.id == oid).with_for_update()).scalar_one_or_none()
    if not o:
        raise HTTPException(404, "Заявка не найдена")
    if o.status != "open":
        raise HTTPException(409, "Заявка уже закрыта")
    return o

@router.post("/orders/{oid}/take", response_model=s.OrderOut)
def take(oid: int, u=Depends(user_dep), db=Depends(db_dep)):
    o = open_order(db, oid)
    if o.user_id == u.id:
        raise HTTPException(400, "Нельзя принять собственную заявку")
    acc = lock_accounts(db, o.user_id, u.id)
    maker, taker = acc[o.user_id], acc[u.id]
    if o.side == "sell":  # maker продаёт SBX, taker покупает
        if taker.usd < o.total:
            raise HTTPException(400, "Недостаточно USD")
        taker.usd -= o.total; maker.usd += o.total
        maker.asset_locked -= o.amount; taker.asset += o.amount
        log(db, u.id, "trade_buy", -o.total, o.amount, f"Заявка #{o.id}")
        log(db, o.user_id, "trade_sell", o.total, -o.amount, f"Заявка #{o.id}")
    else:  # maker покупает SBX, taker продаёт
        if taker.asset < o.amount:
            raise HTTPException(400, "Недостаточно SBX")
        taker.asset -= o.amount; maker.asset += o.amount
        maker.usd_locked -= o.total; taker.usd += o.total
        log(db, u.id, "trade_sell", o.total, -o.amount, f"Заявка #{o.id}")
        log(db, o.user_id, "trade_buy", -o.total, o.amount, f"Заявка #{o.id}")
    o.status, o.taker_id, o.closed_at = "filled", u.id, datetime.now(timezone.utc)
    db.commit()
    return o

@router.post("/orders/{oid}/cancel", response_model=s.OrderOut)
def cancel(oid: int, u=Depends(user_dep), db=Depends(db_dep)):
    o = open_order(db, oid)
    if o.user_id != u.id and u.role != "admin":
        raise HTTPException(403, "Это чужая заявка")
    acc = lock_accounts(db, o.user_id)[o.user_id]
    if o.side == "buy":
        acc.usd_locked -= o.total; acc.usd += o.total
    else:
        acc.asset_locked -= o.amount; acc.asset += o.amount
    o.status, o.closed_at = "cancelled", datetime.now(timezone.utc)
    db.commit()
    return o

@router.get("/transactions", response_model=list[s.TxnOut])
def my_txns(u=Depends(user_dep), db=Depends(db_dep)):
    return db.scalars(select(m.Txn).where(m.Txn.user_id == u.id).order_by(m.Txn.id.desc()).limit(200)).all()

# ---------- admin ----------
@router.get("/admin/stats")
def stats(a=Depends(admin_dep), db=Depends(db_dep)):
    count = lambda col, *w: db.scalar(select(func.count(col)).where(*w)) or 0
    return dict(
        users=count(m.User.id), blocked=count(m.User.id, m.User.is_active.is_(False)),
        open_orders=count(m.Order.id, m.Order.status == "open"),
        filled_orders=count(m.Order.id, m.Order.status == "filled"),
        volume_usd=db.scalar(select(func.coalesce(func.sum(m.Order.total), 0)).where(m.Order.status == "filled")),
        transactions=count(m.Txn.id))

@router.get("/admin/users")
def users(a=Depends(admin_dep), db=Depends(db_dep)):
    return [user_dict(u) for u in db.scalars(select(m.User).order_by(m.User.id)).all()]

@router.patch("/admin/users/{uid}")
def patch_user(uid: int, b: s.UserPatch, a=Depends(admin_dep), db=Depends(db_dep)):
    u = db.get(m.User, uid)
    if not u:
        raise HTTPException(404, "Пользователь не найден")
    if u.id == a.id:
        raise HTTPException(400, "Нельзя менять собственную роль или статус")
    if b.is_active is not None: u.is_active = b.is_active
    if b.role is not None: u.role = b.role
    db.commit()
    return user_dict(u)

@router.post("/admin/users/{uid}/adjust")
def adjust(uid: int, b: s.Adjust, a=Depends(admin_dep), db=Depends(db_dep)):
    u = db.get(m.User, uid)
    if not u:
        raise HTTPException(404, "Пользователь не найден")
    acc = lock_accounts(db, uid)[uid]
    if acc.usd + b.usd < 0 or acc.asset + b.asset < 0:
        raise HTTPException(400, "Баланс не может стать отрицательным")
    acc.usd += b.usd; acc.asset += b.asset
    log(db, uid, "admin_adjust", b.usd, b.asset, b.note or "Корректировка администратором")
    db.commit()
    return user_dict(u)

@router.get("/admin/orders", response_model=list[s.OrderOut])
def all_orders(a=Depends(admin_dep), db=Depends(db_dep)):
    return db.scalars(select(m.Order).order_by(m.Order.id.desc()).limit(300)).all()

@router.get("/admin/transactions", response_model=list[s.TxnOut])
def all_txns(a=Depends(admin_dep), db=Depends(db_dep)):
    return db.scalars(select(m.Txn).order_by(m.Txn.id.desc()).limit(300)).all()
