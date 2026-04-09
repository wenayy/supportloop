"""
Drain Template Routes - CRUD for drain templates
"""

from fastapi import APIRouter, HTTPException, Request
import uuid
import httpx
import logging
from datetime import datetime, timezone

from config import SUBY_API_KEY, SUBY_API_URL, SUBY_PAYMENT_METHODS, FRONTEND_URL
from database import db
from models.schemas import DrainTemplateCreate
from utils.auth_helpers import get_current_user

router = APIRouter(prefix="/api/drains", tags=["drains"])
logger = logging.getLogger(__name__)


@router.post("")
async def create_drain_template(body: DrainTemplateCreate, request: Request):
    user = await get_current_user(request)

    if body.mode not in ("fixed", "random"):
        raise HTTPException(status_code=400, detail="Mode must be 'fixed' or 'random'")
    if not body.amounts or len(body.amounts) == 0:
        raise HTTPException(status_code=400, detail="At least one amount is required")
    for amt in body.amounts:
        if amt <= 0:
            raise HTTPException(status_code=400, detail="All amounts must be positive")

    slug = f"drain-{uuid.uuid4().hex[:8]}"

    suby_products = {}
    suby_warnings = []
    async with httpx.AsyncClient(timeout=30.0) as http_client:
        for amount in body.amounts:
            price_cents = str(int(amount * 100))
            product_id = None

            methods_to_try = [SUBY_PAYMENT_METHODS]
            if "CARD" in SUBY_PAYMENT_METHODS and ["CRYPTO"] not in methods_to_try:
                methods_to_try.append(["CRYPTO"])

            for methods in methods_to_try:
                # Add a tiny unique suffix to prevent name collisions on Suby
                unique_name = f"{body.name} - ${amount} ({uuid.uuid4().hex[:4]})"
                product_data = {
                    "name": unique_name,
                    "priceCents": price_cents,
                    "currency": "USD",
                    "frequencyInDays": None,
                    "platform": "WEB",
                    "paymentMethods": methods
                }

                try:
                    resp = await http_client.post(
                        f"{SUBY_API_URL}/product/create",
                        json=product_data,
                        headers={
                            "x-suby-api-key": SUBY_API_KEY,
                            "Content-Type": "application/json"
                        }
                    )
                    result = resp.json() if resp.status_code in (200, 201, 400, 403) else {}

                    if resp.status_code in (200, 201) and result.get("success") and result.get("data", {}).get("id"):
                        product_id = result["data"]["id"]
                        suby_products[price_cents] = product_id
                        logger.info(f"Created Suby product for ${amount}: {product_id} (methods: {methods})")
                        break
                    else:
                        error_msg = result.get("message", f"HTTP {resp.status_code}")
                        logger.warning(f"Suby product for ${amount} with {methods}: {error_msg}")
                except Exception as e:
                    logger.error(f"Error creating Suby product for ${amount}: {e}")

            if not product_id:
                suby_warnings.append(f"Failed to create product for ${amount}")

    template_doc = {
        "template_id": f"tmpl_{uuid.uuid4().hex[:12]}",
        "creator_id": user["user_id"],
        "creator_name": user.get("name", ""),
        "name": body.name.strip(),
        "slug": slug,
        "amounts": body.amounts,
        "mode": body.mode,
        "max_limit": body.max_limit,
        "suby_products": suby_products,
        "active": True,
        "total_sessions": 0,
        "total_earned": 0.0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.drain_templates.insert_one(template_doc)

    template_doc.pop("_id", None)
    template_doc["share_url"] = f"{FRONTEND_URL}/drain/{slug}"
    if suby_warnings:
        template_doc["suby_warnings"] = list(set(suby_warnings))
    return template_doc


@router.get("")
async def list_drain_templates(request: Request):
    user = await get_current_user(request)
    templates = await db.drain_templates.find(
        {"creator_id": user["user_id"]}, {"_id": 0}
    ).to_list(100)

    for t in templates:
        t["share_url"] = f"{FRONTEND_URL}/drain/{t['slug']}"
    return templates


@router.get("/{slug}")
async def get_drain_template(slug: str):
    logger.info(f"🔍 Searching for drain template with slug: {slug}")
    template = await db.drain_templates.find_one({"slug": slug}, {"_id": 0})
    if not template:
        logger.warning(f"❌ Drain template NOT FOUND for slug: {slug}")
        raise HTTPException(status_code=404, detail="Drain template not found")

    return {
        "template_id": template["template_id"],
        "name": template["name"],
        "slug": template["slug"],
        "amounts": template["amounts"],
        "mode": template["mode"],
        "max_limit": template["max_limit"],
        "creator_name": template.get("creator_name", ""),
        "active": template["active"],
        "created_at": template["created_at"]
    }


@router.delete("/{template_id}")
async def delete_drain_template(template_id: str, request: Request):
    user = await get_current_user(request)
    result = await db.drain_templates.update_one(
        {"template_id": template_id, "creator_id": user["user_id"]},
        {"$set": {"active": False}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Template not found or not yours")
    return {"message": "Template deactivated"}
