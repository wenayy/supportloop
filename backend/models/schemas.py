"""
DrainLoop Pydantic Models (Request/Response schemas)
"""

from pydantic import BaseModel
from typing import List, Optional


class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


class LoginRequest(BaseModel):
    email: str
    password: str


class SessionAuthRequest(BaseModel):
    session_id: str


class DrainTemplateCreate(BaseModel):
    name: str
    amounts: List[float]
    mode: str = "fixed"
    max_limit: Optional[float] = None


class SessionCreate(BaseModel):
    template_slug: str
    payer_name: Optional[str] = None
    payer_email: Optional[str] = None


class PaymentCreate(BaseModel):
    session_id: str
    amount: float


class WithdrawalCreate(BaseModel):
    amount: float
    wallet_address: str
    wallet_network: str = "EVM"


class WalletUpdate(BaseModel):
    wallet_address: str
    wallet_network: str = "EVM"


class WithdrawalStatusUpdate(BaseModel):
    status: str
    tx_hash: Optional[str] = None
