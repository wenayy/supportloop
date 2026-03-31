"""
Webhook Routes - Suby.fi webhook handler with proper signature verification
"""

from fastapi import APIRouter, HTTPException, Request
import json
import uuid
import logging
from datetime import datetime, timezone

from config import SUBY_WEBHOOK_SECRET, PLATFORM_FEE_PERCENT, CREATOR_SHARE_PERCENT
from database import db
from utils.webhook_verification import verify_webhook_signature

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])
logger = logging.getLogger(__name__)


@router.post("/suby")
async def handle_suby_webhook(request: Request):
    """
    Handle incoming webhooks from Suby.fi payment processor.
    Uses Standard Webhooks signature verification.
    """
    raw_body = await request.body()

    # Verify webhook signature (raises ValueError on failure)
    headers = dict(request.headers)
    try:
        verify_webhook_signature(raw_body, headers, SUBY_WEBHOOK_SECRET)
    except ValueError as e:
        logger.warning(f"Webhook signature verification failed: {e}")
        raise HTTPException(status_code=401, detail=f"Webhook signature invalid: {e}")

    # Parse verified payload
    raw_body_str = raw_body.decode("utf-8")
    webhook = json.loads(raw_body_str)

    event_id = webhook.get("id", "")
    event_type = webhook.get("type", "")
    payment_data = webhook.get("data", {}).get("payment", {})
    context_data = webhook.get("data", {}).get("context", {})

    logger.info(f"Webhook received: {event_type} | Event ID: {event_id}")
    logger.info(f"Payment ID: {payment_data.get('id')}, Status: {payment_data.get('status')}")

    # Determine if this is a successful payment
    payment_status = payment_data.get("status", "")
    is_success_event = event_type in ("CHECKOUT_SUCCESS", "PAYMENT_SUCCESS", "TX_SUCCESS")
    is_success_status = payment_status in ("TX_SUCCESS", "COMPLETED", "SUCCESS", "CHECKOUT_SUCCESS", "PAYMENT_SUCCESS")

    if is_success_event or is_success_status:
        metadata = context_data.get("metadata") or {}
        session_id = metadata.get("session_id")
        creator_id = metadata.get("creator_id")
        amount = metadata.get("amount")
        payment_ref = metadata.get("payment_ref")

        if not session_id or not creator_id or not amount:
            logger.warning(f"Webhook missing metadata: {metadata}")
            return {"received": True, "processed": False, "reason": "missing metadata"}

        # Duplicate prevention
        suby_payment_id = payment_data.get("id", "")
        if suby_payment_id:
            existing = await db.ledger.find_one({"payment_id": suby_payment_id})
            if existing:
                logger.info(f"Duplicate webhook for payment {suby_payment_id}, skipping")
                return {"received": True, "processed": False, "reason": "duplicate"}

        # Commission split
        platform_fee = round(amount * (PLATFORM_FEE_PERCENT / 100), 2)
        creator_earning = round(amount * (CREATOR_SHARE_PERCENT / 100), 2)

        # Ledger entry (source of truth)
        ledger_entry = {
            "ledger_id": f"led_{uuid.uuid4().hex[:12]}",
            "payment_id": suby_payment_id,
            "payment_ref": payment_ref or context_data.get("externalRef", ""),
            "session_id": session_id,
            "creator_id": creator_id,
            "template_id": metadata.get("template_id", ""),
            "amount": amount,
            "platform_fee": platform_fee,
            "creator_earning": creator_earning,
            "tx_hash": payment_data.get("txHash"),
            "payment_source": payment_data.get("source"),
            "customer_email": payment_data.get("customerEmail"),
            "event_type": event_type,
            "webhook_event_id": event_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.ledger.insert_one(ledger_entry)

        # Update session totals
        session_update = await db.sessions.find_one_and_update(
            {"session_id": session_id},
            {
                "$inc": {"total_spent": amount, "payment_count": 1},
                "$set": {"updated_at": datetime.now(timezone.utc).isoformat()}
            }
        )

        # Auto-complete session if max limit reached
        if session_update:
            new_total = (session_update.get("total_spent", 0) or 0) + amount
            max_limit = session_update.get("max_limit")
            if max_limit and new_total >= max_limit:
                await db.sessions.update_one(
                    {"session_id": session_id},
                    {"$set": {"status": "completed"}}
                )

        # Update creator balance
        await db.users.update_one(
            {"user_id": creator_id},
            {"$inc": {"balance": creator_earning}}
        )

        # Update template earnings
        await db.drain_templates.update_one(
            {"template_id": metadata.get("template_id", "")},
            {"$inc": {"total_earned": creator_earning}}
        )

        # Mark pending payment as completed
        if payment_ref:
            await db.pending_payments.update_one(
                {"payment_ref": payment_ref},
                {"$set": {"status": "completed"}}
            )

        logger.info(f"Payment processed: ${amount} -> creator ${creator_earning}, platform ${platform_fee}")
        return {"received": True, "processed": True}

    elif event_type == "PAYMENT_FAILED":
        metadata = context_data.get("metadata") or {}
        payment_ref = metadata.get("payment_ref")
        if payment_ref:
            await db.pending_payments.update_one(
                {"payment_ref": payment_ref},
                {"$set": {"status": "failed"}}
            )
        logger.info(f"Payment failed: {payment_data.get('id')}")
        return {"received": True, "processed": True, "event": "payment_failed"}

    logger.info(f"Webhook event {event_type} acknowledged")
    return {"received": True, "processed": False, "event": event_type}
