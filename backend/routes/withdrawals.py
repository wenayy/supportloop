"""
Withdrawal Routes - Creator withdrawal requests
"""

from fastapi import APIRouter, HTTPException, Request
import uuid
import logging
from datetime import datetime, timezone

from database import db
from models.schemas import WithdrawalCreate
from utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api/withdrawals", tags=["withdrawals"])
logger = logging.getLogger(__name__)


@router.post("")
async def create_withdrawal(body: WithdrawalCreate, request: Request):
    user = await get_current_user(request)

    if body.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    if body.amount > user.get("balance", 0):
        raise HTTPException(status_code=400, detail="Insufficient balance")
    if not body.wallet_address or len(body.wallet_address.strip()) < 10:
        raise HTTPException(status_code=400, detail="A valid wallet address is required")
    if body.wallet_network not in ("EVM", "SOL"):
        raise HTTPException(status_code=400, detail="Network must be 'EVM' or 'SOL'")

    withdrawal_doc = {
        "withdrawal_id": f"wd_{uuid.uuid4().hex[:12]}",
        "creator_id": user["user_id"],
        "creator_email": user["email"],
        "creator_name": user.get("name", ""),
        "amount": body.amount,
        "wallet_address": body.wallet_address.strip(),
        "wallet_network": body.wallet_network,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "processed_at": None,
        "tx_hash": None
    }
    await db.withdrawals.insert_one(withdrawal_doc)

    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$inc": {"balance": -body.amount}}
    )

    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {
            "wallet_address": body.wallet_address.strip(),
            "wallet_network": body.wallet_network
        }}
    )

    withdrawal_doc.pop("_id", None)
    return withdrawal_doc


@router.get("")
async def list_withdrawals(request: Request):
    user = await get_current_user(request)
    withdrawals = await db.withdrawals.find(
        {"creator_id": user["user_id"]}, {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    return withdrawals
