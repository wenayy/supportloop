"""
Payment Routes - Payment creation via Suby.fi
"""

from fastapi import APIRouter, HTTPException
import uuid
import httpx
import logging
from datetime import datetime, timezone

from config import SUBY_API_KEY, SUBY_API_URL, FRONTEND_URL
from database import db
from models.schemas import PaymentCreate

router = APIRouter(prefix="/api/payments", tags=["payments"])
logger = logging.getLogger(__name__)


@router.post("/create")
async def create_payment(body: PaymentCreate):
    session = await db.sessions.find_one({"session_id": body.session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    template = await db.drain_templates.find_one(
        {"template_id": session["template_id"]}, {"_id": 0}
    )
    if not template:
        raise HTTPException(status_code=404, detail="Drain template not found")

    if body.amount not in template["amounts"]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid amount. Allowed amounts: {template['amounts']}"
        )

    if session.get("max_limit") and (session["total_spent"] + body.amount) > session["max_limit"]:
        raise HTTPException(status_code=400, detail="Payment would exceed session limit")

    price_cents = str(int(body.amount * 100))
    suby_product_id = template.get("suby_products", {}).get(price_cents)

    if not suby_product_id:
        raise HTTPException(
            status_code=400,
            detail="Payment product not configured for this amount. The drain creator may need to recreate the template."
        )

    payment_ref = f"pay_{uuid.uuid4().hex[:12]}"

    customer_email = session.get("payer_email") or "payer@drainloop.app"
    payment_data = {
        "productId": suby_product_id,
        "customerEmail": customer_email,
        "externalRef": payment_ref,
        "metadata": {
            "session_id": body.session_id,
            "creator_id": session["creator_id"],
            "template_id": session["template_id"],
            "amount": body.amount,
            "payment_ref": payment_ref
        },
        "successUrl": f"{FRONTEND_URL}/session/{body.session_id}?payment=success&ref={payment_ref}",
        "cancelUrl": f"{FRONTEND_URL}/session/{body.session_id}?payment=cancelled"
    }

    async with httpx.AsyncClient(timeout=30.0) as http_client:
        try:
            resp = await http_client.post(
                f"{SUBY_API_URL}/payment/initiate",
                json=payment_data,
                headers={
                    "x-suby-api-key": SUBY_API_KEY,
                    "Content-Type": "application/json"
                }
            )

            if resp.status_code not in (200, 201):
                error_body = resp.text
                print(f"❌ SUBY ERROR: Status {resp.status_code} - {error_body}")
                logger.error(f"Suby payment creation failed: {resp.status_code} - {error_body}")
                raise HTTPException(status_code=502, detail=f"Payment service error: {error_body}")

            result = resp.json()
            if not result.get("success") or not result.get("data", {}).get("paymentUrl"):
                logger.error(f"Suby unexpected response: {result}")
                raise HTTPException(status_code=502, detail="Payment service returned invalid response")

            payment_url = result["data"]["paymentUrl"]
            payment_id = result["data"].get("paymentId", "")

            await db.pending_payments.insert_one({
                "payment_ref": payment_ref,
                "payment_id": payment_id,
                "session_id": body.session_id,
                "creator_id": session["creator_id"],
                "template_id": session["template_id"],
                "amount": body.amount,
                "status": "pending",
                "created_at": datetime.now(timezone.utc).isoformat()
            })

            logger.info(f"Payment created: {payment_ref} -> {payment_url}")

            return {
                "payment_url": payment_url,
                "payment_ref": payment_ref,
                "payment_id": payment_id
            }

        except httpx.RequestError as e:
            logger.error(f"Suby API request failed: {e}")
            raise HTTPException(status_code=502, detail="Could not connect to payment service")
