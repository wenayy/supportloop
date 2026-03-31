"""
Profile Routes - Wallet management
"""

from fastapi import APIRouter, HTTPException, Request

from database import db
from models.schemas import WalletUpdate
from utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/wallet")
async def get_wallet(request: Request):
    user = await get_current_user(request)
    return {
        "wallet_address": user.get("wallet_address", ""),
        "wallet_network": user.get("wallet_network", "EVM"),
    }


@router.put("/wallet")
async def update_wallet(body: WalletUpdate, request: Request):
    user = await get_current_user(request)
    if not body.wallet_address or len(body.wallet_address.strip()) < 10:
        raise HTTPException(status_code=400, detail="Invalid wallet address")
    if body.wallet_network not in ("EVM", "SOL"):
        raise HTTPException(status_code=400, detail="Network must be 'EVM' or 'SOL'")

    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {
            "wallet_address": body.wallet_address.strip(),
            "wallet_network": body.wallet_network
        }}
    )
    return {"message": "Wallet updated", "wallet_address": body.wallet_address.strip()}
