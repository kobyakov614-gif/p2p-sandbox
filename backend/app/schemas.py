from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict

class Creds(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=128)

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class Amount(BaseModel):
    amount: Decimal = Field(gt=0, le=10000, decimal_places=2)

class OrderIn(BaseModel):
    side: Literal["buy", "sell"]
    amount: Decimal = Field(gt=0, le=1000000, decimal_places=4)
    price: Decimal = Field(gt=0, le=1000000, decimal_places=2)

class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class OrderOut(ORM):
    id: int
    user_id: int
    user_email: str
    side: str
    amount: Decimal
    price: Decimal
    total: Decimal
    status: str
    taker_id: Optional[int]
    created_at: datetime
    closed_at: Optional[datetime]

class TxnOut(ORM):
    id: int
    user_id: int
    user_email: str
    kind: str
    usd: Decimal
    asset: Decimal
    note: str
    created_at: datetime

class UserPatch(BaseModel):
    is_active: Optional[bool] = None
    role: Optional[Literal["user", "admin"]] = None

class Adjust(BaseModel):
    usd: Decimal = Field(default=Decimal(0), ge=-1000000, le=1000000, decimal_places=2)
    asset: Decimal = Field(default=Decimal(0), ge=-1000000, le=1000000, decimal_places=4)
    note: str = Field(default="", max_length=150)
