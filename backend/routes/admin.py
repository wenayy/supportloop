"""
Admin Routes - Platform management (admin-only)
"""

from fastapi import APIRouter, HTTPException, Request
import logging
from datetime import datetime, timezone
from typing import Optional

from database import db
from models.schemas import WithdrawalStatusUpdate
from utils.auth_helpers import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])
logger = logging.getLogger(__name__)


@router.get("/withdrawals")
async def admin_list_withdrawals(request: Request, status: Optional[str] = None):
    await require_admin(request)
    query = {}
    if status:
        query["status"] = status
    withdrawals = await db.withdrawals.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    return withdrawals


@router.put("/withdrawals/{withdrawal_id}")
async def admin_update_withdrawal(withdrawal_id: str, body: WithdrawalStatusUpdate, request: Request):
    await require_admin(request)

    if body.status not in ("completed", "rejected"):
        raise HTTPException(status_code=400, detail="Status must be 'completed' or 'rejected'")

    withdrawal = await db.withdrawals.find_one({"withdrawal_id": withdrawal_id}, {"_id": 0})
    if not withdrawal:
        raise HTTPException(status_code=404, detail="Withdrawal not found")
    if withdrawal["status"] not in ("pending", "processing"):
        raise HTTPException(status_code=400, detail=f"Cannot update withdrawal with status '{withdrawal['status']}'")

    update_fields = {
        "status": body.status,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
    if body.tx_hash:
        update_fields["tx_hash"] = body.tx_hash

    await db.withdrawals.update_one(
        {"withdrawal_id": withdrawal_id},
        {"$set": update_fields}
    )

    if body.status == "rejected":
        await db.users.update_one(
            {"user_id": withdrawal["creator_id"]},
            {"$inc": {"balance": withdrawal["amount"]}}
        )
        logger.info(f"Withdrawal {withdrawal_id} rejected, ${withdrawal['amount']} returned to {withdrawal['creator_id']}")

    logger.info(f"Withdrawal {withdrawal_id} marked as {body.status}")
    return {"message": f"Withdrawal marked as {body.status}", "withdrawal_id": withdrawal_id}


@router.get("/stats")
async def admin_stats(request: Request):
    await require_admin(request)

    total_users = await db.users.count_documents({})
    total_templates = await db.drain_templates.count_documents({"active": True})
    total_sessions = await db.sessions.count_documents({})

    revenue_pipeline = [
        {"$group": {
            "_id": None,
            "total_volume": {"$sum": "$amount"},
            "total_platform_fee": {"$sum": "$platform_fee"},
            "total_creator_earnings": {"$sum": "$creator_earning"},
            "total_payments": {"$sum": 1}
        }}
    ]
    revenue = await db.ledger.aggregate(revenue_pipeline).to_list(1)

    pending_wd = await db.withdrawals.aggregate([
        {"$match": {"status": "pending"}},
        {"$group": {"_id": None, "total": {"$sum": "$amount"}, "count": {"$sum": 1}}}
    ]).to_list(1)

    return {
        "total_users": total_users,
        "total_templates": total_templates,
        "total_sessions": total_sessions,
        "total_volume": revenue[0]["total_volume"] if revenue else 0,
        "platform_revenue": revenue[0]["total_platform_fee"] if revenue else 0,
        "total_creator_earnings": revenue[0]["total_creator_earnings"] if revenue else 0,
        "total_payments": revenue[0]["total_payments"] if revenue else 0,
        "pending_withdrawals_amount": pending_wd[0]["total"] if pending_wd else 0,
        "pending_withdrawals_count": pending_wd[0]["count"] if pending_wd else 0,
    }
