"""
Balance & Ledger Routes - Creator financial data
"""

from fastapi import APIRouter, Request

from config import FRONTEND_URL
from database import db
from utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api", tags=["balance"])


@router.get("/balance")
async def get_balance(request: Request):
    user = await get_current_user(request)

    pipeline = [
        {"$match": {"creator_id": user["user_id"]}},
        {"$group": {
            "_id": None,
            "total_earned": {"$sum": "$creator_earning"},
            "total_payments": {"$sum": 1},
            "total_volume": {"$sum": "$amount"}
        }}
    ]
    stats = await db.ledger.aggregate(pipeline).to_list(1)

    pending_wd = await db.withdrawals.aggregate([
        {"$match": {"creator_id": user["user_id"], "status": "pending"}},
        {"$group": {"_id": None, "total": {"$sum": "$amount"}}}
    ]).to_list(1)

    return {
        "balance": user.get("balance", 0.0),
        "total_earned": stats[0]["total_earned"] if stats else 0.0,
        "total_payments": stats[0]["total_payments"] if stats else 0,
        "total_volume": stats[0]["total_volume"] if stats else 0.0,
        "pending_withdrawals": pending_wd[0]["total"] if pending_wd else 0.0
    }


@router.get("/ledger")
async def get_ledger(request: Request):
    user = await get_current_user(request)
    entries = await db.ledger.find(
        {"creator_id": user["user_id"]}, {"_id": 0}
    ).sort("created_at", -1).to_list(200)
    return entries


@router.get("/dashboard/stats")
async def get_dashboard_stats(request: Request):
    user = await get_current_user(request)
    creator_id = user["user_id"]

    templates = await db.drain_templates.find(
        {"creator_id": creator_id}, {"_id": 0}
    ).to_list(100)

    for t in templates:
        t["share_url"] = f"{FRONTEND_URL}/drain/{t['slug']}"

    active_sessions = await db.sessions.count_documents(
        {"creator_id": creator_id, "status": "active"}
    )

    recent_transactions = await db.ledger.find(
        {"creator_id": creator_id}, {"_id": 0}
    ).sort("created_at", -1).to_list(10)

    return {
        "templates": templates,
        "active_sessions": active_sessions,
        "recent_transactions": recent_transactions,
        "balance": user.get("balance", 0.0)
    }
